<template>
  <div class="studio" :class="{ live: onAir || phase === 'reveal' }">
    <section v-if="phase === 'cold'" class="cold">
      <div class="bars" aria-hidden="true"><span v-for="c in BARS" :key="c" :style="{ background: c }"></span></div>
      <p class="floor">📣 “Producer to the control room!”</p>
      <h1 class="title">QUIZ SHOWDOWN</h1>
      <p>Gigsy TV Studio · You are the <strong>TV Producer</strong></p>
      <div class="actions">
        <button class="btn sun" @click="phase = 'preshow'; sound.play('ui.door')">🎬 Take your seat</button>
        <NuxtLink to="/" class="btn secondary">← Back to Gigsy City</NuxtLink>
      </div>
    </section>

    <section v-else-if="phase === 'preshow'" class="preshow">
      <h2>📼 Pick tonight's episode</h2>
      <p class="hint light">Slide a tape into the deck, then flip the GO LIVE switch.</p>
      <div class="tapes">
        <button v-for="t in TOPICS" :key="t.name" class="tape" :class="{ on: topic === t.name }" @click="topic = t.name; sound.play('quiz.roll')">
          <span class="tape-emoji">{{ t.emoji }}</span><span class="tape-label">{{ t.name }}</span>
        </button>
      </div>
      <div class="switch-box">
        <button class="cover" :class="{ open: coverOpen }" :aria-label="coverOpen ? 'Close switch cover' : 'Lift switch cover'" @click="coverOpen = !coverOpen; sound.play('ui.tap')">{{ coverOpen ? '' : 'LIFT' }}</button>
        <button class="go-live" :disabled="!coverOpen || busy" @click="goLive">GO LIVE</button>
      </div>
      <p v-if="countdown" class="countdown pop-in">{{ countdown }}</p>
    </section>

    <section v-else class="control-room">
      <header class="hud">
        <NuxtLink to="/" class="back-link light">← City</NuxtLink>
        <span class="tally" :class="{ on: onAir }">● ON AIR</span>
        <span class="hud-chip">Episode: {{ game?.topic?.toUpperCase() }}</span>
        <span class="hud-chip">Round {{ game?.round }}/{{ game?.rounds }}</span>
        <span class="timecode" :class="{ low: remaining <= 5 && onAir }">TC 00:00:{{ String(Math.max(0, remaining)).padStart(2, '0') }}</span>
        <span class="goal-line">🎯 Make the right call and grow the ratings</span>
        <BrainChip />
      </header>

      <div class="wall">
        <div class="cams">
          <div v-for="c in CONTESTANTS" :key="c.key" class="monitor cam" :class="revealClass(c.key)">
            <span class="cam-label">CAM {{ c.cam }}</span>
            <div class="cam-face" aria-hidden="true">{{ c.emoji }}</div>
            <strong>{{ c.name }}</strong>
            <span v-if="onAir" class="cam-state">{{ camLocked[c.key] ? '🔒 locked in' : '🤔 thinking…' }}</span>
            <span v-else-if="reveal" class="cam-state">picked {{ letter(reveal.choices[c.key]) }} {{ reveal.gained[c.key] ? '✔' : '✖' }}</span>
            <small v-if="reveal && !onAir" class="reason">“{{ reveal.reasons[c.key] }}”</small>
          </div>
        </div>

        <div class="program monitor">
          <span class="cam-label">PROGRAM</span>
          <template v-if="onAir">
            <h2 class="q pop-in">{{ onAir.question }}</h2>
            <div class="options">
              <div v-for="(o, i) in onAir.options" :key="i" class="opt" :class="{ mine: picked === i }"><b>{{ letter(i) }}</b> {{ o }}</div>
            </div>
            <div class="lower-third">🎤 <strong>Host Hana:</strong> {{ onAir.host_line }}</div>
          </template>
          <template v-else-if="reveal">
            <h2 class="q">{{ reveal.question }}</h2>
            <div class="options">
              <div v-for="(o, i) in reveal.options" :key="i" class="opt" :class="{ gold: revealStep >= 1 && i === reveal.correct, mine: reveal.choices.player === i, wrong: revealStep >= 1 && reveal.choices.player === i && i !== reveal.correct }">
                <b>{{ letter(i) }}</b> {{ o }}
              </div>
            </div>
            <p v-if="reveal.late" class="late">⏰ Missed the cue: no answer this round.</p>
          </template>
          <div v-else class="standby">STAND BY</div>
        </div>

        <aside class="side">
          <div class="ratings monitor">
            <span class="cam-label">RATINGS</span>
            <div class="vu" aria-label="Ratings meter"><span :style="{ height: Math.min(100, (shownPoints / 50) * 100) + '%' }"></span></div>
            <strong>{{ shownPoints }} pts</strong>
          </div>
          <ol class="rundown">
            <li v-for="n in game?.rounds || 5" :key="n" :class="{ done: n < (game?.round || 0) || (n === game?.round && !onAir), live: n === game?.round && onAir }">
              {{ n < (game?.round || 0) || (n === game?.round && !onAir) ? '✔' : n === game?.round ? '▶' : '○' }} Round {{ n }}
            </li>
          </ol>
        </aside>
      </div>

      <div class="desk">
        <div v-if="onAir" class="call-pad" aria-label="Producer's call">
          <button v-for="(o, i) in onAir.options" :key="i" class="arcade" :class="'c' + i" :disabled="picked !== null || busy" @click="answer(i)">
            <span>{{ letter(i) }}</span><small>key {{ i + 1 }}</small>
          </button>
        </div>
        <div v-else-if="game?.status === 'finished'" class="wrap pop-in">
          <div class="clapper" aria-hidden="true">🎬</div>
          <h2>THAT'S A WRAP!</h2>
          <div class="report">
            <div v-for="r in game.reveals" :key="r.number" class="bar"><span :style="{ height: (r.gained.player ? 100 : 12) + '%' }"></span><small>R{{ r.number }}</small></div>
          </div>
          <p><strong>{{ game.scores.player }} ratings points.</strong> Panel: Izzy {{ game.scores.rookie }}, Prof. Ong {{ game.scores.professor }}, Jay {{ game.scores.joker }}.</p>
          <p v-if="game.beat_the_panel" class="ok-text">🏆 You beat the whole panel!</p>
          <button class="btn sun" @click="showResults = true">See my shift report</button>
        </div>
        <div v-else class="mixer">
          <p v-if="reveal && revealStep >= 2" class="ticker">📰 Research desk (Checker Chen): {{ reveal.note }}</p>
          <button class="btn sun roll" :disabled="busy" @click="next">⏯ ROLL round {{ (game?.round || 0) + 1 }}</button>
        </div>
      </div>
    </section>

    <ShiftResults v-if="showResults" game="quiz" title="That's a wrap!" :message="`You scored ${game?.scores?.player} ratings points.`" :before="before" @again="restart" />
  </div>
</template>

<script setup lang="ts">
const BARS = ['#fff', '#ffd43b', '#3bc9db', '#51cf66', '#cc5de8', '#ff6b6b', '#339af0']
const TOPICS = [
  { name: 'Science', emoji: '🔬' }, { name: 'Maths', emoji: '➗' }, { name: 'Geography', emoji: '🗺️' }, { name: 'Animals and Nature', emoji: '🦋' },
  { name: 'Space', emoji: '🪐' }, { name: 'Human Body and Health', emoji: '🫀' }, { name: 'Malaysia and the World', emoji: '🇲🇾' }, { name: 'General Knowledge', emoji: '💡' },
]
const CONTESTANTS = [
  { key: 'rookie', name: 'Intern Izzy', emoji: '🧑‍🎓', cam: 1 },
  { key: 'professor', name: 'Prof. Ong', emoji: '👨‍🏫', cam: 2 },
  { key: 'joker', name: 'Jester Jay', emoji: '🤡', cam: 3 },
]
const sound = useSound()
const toast = useToast()
const phase = ref<'cold' | 'preshow' | 'live' | 'reveal'>('cold')
const topic = ref('Space')
const coverOpen = ref(false)
const countdown = ref('')
const game = ref<any>(null)
const before = ref<any>(null)
const busy = ref(false)
const picked = ref<number | null>(null)
const remaining = ref(30)
const revealStep = ref(0)
const shownPoints = ref(0)
const showResults = ref(false)
const camLocked = reactive<Record<string, boolean>>({ rookie: false, professor: false, joker: false })
let offset = 0
let timer: ReturnType<typeof setInterval> | null = null
let expiring = false

const onAir = computed(() => game.value?.on_air)
const reveal = computed(() => game.value?.last_reveal)
const letter = (i: number | null) => (i === null || i === undefined ? '—' : 'ABCD'[i])
function revealClass(key: string) {
  if (!reveal.value || onAir.value || revealStep.value < 1) return ''
  return reveal.value.gained[key] ? 'right' : 'wrongcam'
}

function sync(view: any) {
  game.value = view
  offset = view.server_time - Date.now() / 1000
}

function startTimer() {
  stopTimer()
  picked.value = null
  expiring = false
  CONTESTANTS.forEach((c) => { camLocked[c.key] = false; setTimeout(() => { camLocked[c.key] = true; sound.play('quiz.lock') }, 1500 + Math.random() * 6000) })
  const tick = () => {
    if (!onAir.value) return
    const left = Math.ceil(onAir.value.deadline - (Date.now() / 1000 + offset))
    if (left !== remaining.value && left >= 0) sound.play(left <= 5 ? 'quiz.tick_last' : 'quiz.tick')
    remaining.value = Math.max(0, left)
    if (left <= -2 && !expiring) { expiring = true; timeUp() }
  }
  tick()
  timer = setInterval(tick, 250)
}
function stopTimer() { if (timer) clearInterval(timer); timer = null }

async function goLive() {
  busy.value = true
  sound.play('quiz.go_live', { caption: '🔴 ON AIR' })
  try {
    before.value = await api('/api/me/passport').catch(() => null)
    const start = api('/api/games/quiz/games', { body: { topic: topic.value } })
    for (const n of ['3', '2', '1']) { countdown.value = n; sound.play('quiz.tick_last'); await new Promise((r) => setTimeout(r, 700)) }
    countdown.value = ''
    sync(await start)
    phase.value = 'live'
    sound.play('quiz.round_start', { caption: '📺 Round 1' })
    setTimeout(() => sound.play('quiz.question'), 600)
    startTimer()
  } catch (e) { toast.fail(e); countdown.value = '' }
  busy.value = false
}

async function answer(i: number) {
  if (picked.value !== null) return
  picked.value = i
  busy.value = true
  sound.play('quiz.lock', { caption: `🔒 Producer's call: ${letter(i)}` })
  try {
    sync(await api(`/api/games/quiz/games/${game.value.id}/answer`, { body: { choice: i } }))
    await playReveal()
  } catch (e) { toast.fail(e) }
  busy.value = false
}

async function timeUp() {
  stopTimer()
  sound.play('quiz.time_up', { caption: "⏰ Time's up!" })
  try { sync(await api(`/api/games/quiz/games/${game.value.id}`)); await playReveal() } catch (e) { toast.fail(e) }
}

async function playReveal() {
  stopTimer()
  phase.value = 'reveal'
  revealStep.value = 0
  const r = reveal.value
  if (!r) return
  await wait(500)
  revealStep.value = 1
  sound.play(r.gained.player ? 'quiz.correct' : 'quiz.wrong', { caption: r.gained.player ? '✅ Right call!' : '❌ Not this time' })
  for (const c of CONTESTANTS) { await wait(450); sound.play(`quiz.reveal_${c.key}`) }
  const target = game.value.scores.player
  const startPoints = shownPoints.value
  for (let p = startPoints; p <= target; p += 2) { shownPoints.value = p; await wait(30) }
  shownPoints.value = target
  revealStep.value = 2
  if (game.value.status === 'finished') {
    await wait(800)
    sound.play('quiz.wrap', { caption: "🎬 That's a wrap!" })
    await wait(700)
    sound.play(game.value.beat_the_panel ? 'quiz.champion' : 'quiz.final')
    if (game.value.beat_the_panel) import('canvas-confetti').then((m) => m.default({ particleCount: 160, spread: 100 }))
  }
}

async function next() {
  busy.value = true
  sound.play('quiz.roll', { caption: '📼 Rolling…' })
  try {
    sync(await api(`/api/games/quiz/games/${game.value.id}/next`, { body: {} }))
    phase.value = 'live'
    revealStep.value = 0
    sound.play('quiz.question')
    startTimer()
  } catch (e) { toast.fail(e) }
  busy.value = false
}

function restart() {
  showResults.value = false
  game.value = null
  shownPoints.value = 0
  coverOpen.value = false
  phase.value = 'preshow'
}

function onKey(e: KeyboardEvent) {
  if (onAir.value && ['1', '2', '3', '4'].includes(e.key)) answer(Number(e.key) - 1)
}
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))
onMounted(() => { sound.music('music.show'); window.addEventListener('keydown', onKey) })
onBeforeUnmount(() => { stopTimer(); sound.music(null); window.removeEventListener('keydown', onKey) })
</script>

<style scoped>
.studio { min-height: calc(100vh - 64px); background: radial-gradient(ellipse at top, #2a1840, #0d0a17 70%); color: #f3f0ff; }
.cold { text-align: center; padding: 4rem 1rem; }
.bars { display: flex; height: 90px; width: min(520px, 90vw); margin: 0 auto 1rem; border-radius: 6px; overflow: hidden; }
.bars span { flex: 1; animation: pulse 1.2s infinite; }
.floor { font-weight: 800; }
.title { font-family: 'Bebas Neue', sans-serif; font-size: clamp(3rem, 9vw, 6rem); letter-spacing: 0.06em; color: #ff4fa3; text-shadow: 0 0 24px #ff4fa3, 0 0 48px #7c3aed; margin: 0.2em 0; }
.actions { display: flex; gap: 0.7rem; justify-content: center; flex-wrap: wrap; margin-top: 1rem; }
.light { color: #f3f0ff; }
.preshow { max-width: 980px; margin: 0 auto; padding: 2rem 1rem; text-align: center; }
.preshow h2 { font-family: 'Bebas Neue', sans-serif; font-size: 2.6rem; letter-spacing: 0.05em; }
.tapes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.7rem; margin: 1rem 0 2rem; }
.tape { background: #1d1b26; border: 2px solid #3b3550; color: #fff; border-radius: 10px; padding: 0.8rem 0.4rem; display: flex; flex-direction: column; align-items: center; gap: 0.3rem; transition: transform 0.15s; }
.tape.on { border-color: #ffd43b; transform: translateY(-6px); box-shadow: 0 0 0 4px rgba(255, 212, 59, 0.25); }
.tape-emoji { font-size: 1.8rem; }
.tape-label { background: #fff; color: #222; font-weight: 800; font-size: 0.78rem; padding: 0.15em 0.5em; border-radius: 3px; }
.switch-box { position: relative; width: 190px; height: 120px; margin: 0 auto; }
.go-live { position: absolute; inset: 0; border-radius: 16px; border: 6px solid #444; background: radial-gradient(#ff4d4d, #a10000); color: #fff; font-family: 'Bebas Neue', sans-serif; font-size: 2.2rem; letter-spacing: 0.06em; box-shadow: 0 8px 0 #600; }
.go-live:active:not(:disabled) { transform: translateY(6px); box-shadow: 0 2px 0 #600; }
.cover { position: absolute; inset: -6px; z-index: 2; border-radius: 18px; border: 3px solid #ffd43b; background: repeating-linear-gradient(45deg, rgba(255, 212, 59, 0.75) 0 14px, rgba(30, 30, 30, 0.75) 14px 28px); color: #fff; font-weight: 800; transform-origin: top; transition: transform 0.4s; }
.cover.open { transform: rotateX(80deg) translateY(-40px); pointer-events: auto; height: 30px; }
.countdown { font-family: 'Bebas Neue', sans-serif; font-size: 6rem; color: #ff4fa3; margin: 0.5rem 0 0; }
.control-room { padding: 0.8rem 1rem 1.5rem; }
.hud { display: flex; align-items: center; gap: 0.7rem; flex-wrap: wrap; margin-bottom: 0.8rem; }
.tally { font-weight: 800; color: #555; border: 2px solid #555; padding: 0.2em 0.7em; border-radius: 6px; font-family: 'Bebas Neue', sans-serif; letter-spacing: 0.08em; font-size: 1.2rem; }
.tally.on { color: #fff; background: #e03131; border-color: #e03131; box-shadow: 0 0 18px #e03131; animation: pulse 1.6s infinite; }
.hud-chip { background: #1d1b26; border: 1px solid #3b3550; padding: 0.25em 0.7em; border-radius: 6px; font-weight: 800; font-size: 0.85rem; }
.timecode { font-family: 'JetBrains Mono', monospace; font-size: 1.2rem; background: #000; color: #51cf66; padding: 0.2em 0.6em; border-radius: 6px; }
.timecode.low { color: #ff6b6b; animation: pulse 0.5s infinite; }
.wall { display: grid; grid-template-columns: 220px 1fr 200px; gap: 0.8rem; }
.monitor { position: relative; background: #0b0b10; border: 4px solid #2c2c36; border-radius: 12px; padding: 1.4rem 0.8rem 0.8rem; background-image: repeating-linear-gradient(0deg, rgba(255, 255, 255, 0.03) 0 2px, transparent 2px 4px); }
.cam-label { position: absolute; top: 4px; left: 8px; font-family: 'JetBrains Mono', monospace; font-size: 0.7rem; color: #ff6b6b; }
.cams { display: flex; flex-direction: column; gap: 0.6rem; }
.cam { text-align: center; display: flex; flex-direction: column; align-items: center; gap: 0.15rem; }
.cam.right { border-color: #51cf66; }
.cam.wrongcam { border-color: #e03131; }
.cam-face { font-size: 2.2rem; }
.cam-state { font-size: 0.8rem; }
.reason { font-size: 0.72rem; opacity: 0.8; }
.program { min-height: 360px; display: flex; flex-direction: column; }
.q { font-family: var(--font-display); font-size: 1.6rem; text-align: center; margin: 0.6rem 0 1rem; }
.options { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; }
.opt { background: linear-gradient(90deg, #3b1f6b, #1f2a6b); border: 2px solid #5f4bb6; border-radius: 999px; padding: 0.7em 1em; font-weight: 800; transition: all 0.3s; }
.opt b { color: #ffd43b; margin-right: 0.4em; }
.opt.mine { border-color: #ffd43b; }
.opt.gold { background: linear-gradient(90deg, #f59f00, #fcc419); color: #222; border-color: #fff; box-shadow: 0 0 24px #fcc419; }
.opt.gold b { color: #222; }
.opt.wrong { background: #5c1a1a; border-color: #e03131; }
.lower-third { margin-top: auto; background: linear-gradient(90deg, #c2255c, transparent); padding: 0.5em 0.9em; border-left: 6px solid #ffd43b; font-size: 0.95rem; }
.late { color: #ffa8a8; text-align: center; font-weight: 800; }
.standby { margin: auto; font-family: 'Bebas Neue', sans-serif; font-size: 3rem; letter-spacing: 0.2em; opacity: 0.5; animation: pulse 2s infinite; }
.side { display: flex; flex-direction: column; gap: 0.8rem; }
.ratings { text-align: center; }
.vu { height: 160px; width: 46px; margin: 0.3rem auto; background: #1a1a22; border-radius: 6px; display: flex; align-items: flex-end; overflow: hidden; }
.vu span { width: 100%; background: linear-gradient(0deg, #51cf66, #fcc419 60%, #ff6b6b); transition: height 0.4s; }
.rundown { list-style: none; padding: 0.6rem; margin: 0; background: #f8f4e8; color: #333; border-radius: 6px; font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; }
.rundown li.live { color: #e03131; font-weight: 800; }
.rundown li.done { color: #2b8a3e; }
.desk { margin-top: 0.9rem; background: linear-gradient(180deg, #2c2c36, #17171d); border-radius: 18px; padding: 1rem; text-align: center; }
.call-pad { display: flex; gap: 1rem; justify-content: center; }
.arcade { width: 96px; height: 96px; border-radius: 50%; border: 6px solid #111; color: #fff; font-family: 'Bebas Neue', sans-serif; font-size: 2.4rem; display: flex; flex-direction: column; align-items: center; justify-content: center; box-shadow: 0 8px 0 #000, inset 0 -6px 0 rgba(0, 0, 0, 0.3); transition: transform 0.08s; }
.arcade small { font-family: var(--font-body); font-size: 0.6rem; opacity: 0.8; }
.arcade:active:not(:disabled) { transform: translateY(6px); box-shadow: 0 2px 0 #000; }
.arcade.c0 { background: #e03131; } .arcade.c1 { background: #1c7ed6; } .arcade.c2 { background: #2b8a3e; } .arcade.c3 { background: #f08c00; }
.ticker { background: #000; color: #ffd43b; font-family: 'JetBrains Mono', monospace; padding: 0.5em 0.8em; border-radius: 6px; text-align: left; }
.roll { font-size: 1.3rem; }
.wrap h2 { font-family: 'Bebas Neue', sans-serif; font-size: 3rem; letter-spacing: 0.06em; color: #ffd43b; }
.clapper { font-size: 3rem; animation: pop 0.5s; }
.report { display: flex; gap: 0.6rem; justify-content: center; align-items: flex-end; height: 100px; margin: 0.5rem 0; }
.bar { width: 40px; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }
.bar span { width: 100%; background: linear-gradient(0deg, #c2255c, #ff4fa3); border-radius: 6px 6px 0 0; }
@media (max-width: 1000px) { .wall { grid-template-columns: 1fr; } .cams { flex-direction: row; } .tapes { grid-template-columns: repeat(2, 1fr); } .options { grid-template-columns: 1fr; } .arcade { width: 72px; height: 72px; } }
</style>
