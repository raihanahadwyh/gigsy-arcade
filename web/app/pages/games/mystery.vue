<template>
  <div class="mansion" :class="{ dark: phase === 'verdict' }">
    <div class="rain" aria-hidden="true"></div>
    <div v-if="flash" class="lightning" aria-hidden="true"></div>

    <!-- Cold open -->
    <section v-if="phase === 'cold'" class="cold">
      <div class="window" aria-hidden="true">🏚️</div>
      <p class="typed" aria-live="polite">{{ typed }}</p>
      <h1 class="title">MIDNIGHT MANSION</h1>
      <p class="sub">Detective Agency presents · You are the <strong>Detective</strong></p>
      <div class="actions">
        <button class="btn sun" :disabled="busy" @click="takeCase">🔍 Take the case</button>
        <button v-if="resumeId" class="btn secondary" @click="resume">Continue my case</button>
        <NuxtLink to="/" class="btn secondary">← Back to Gigsy City</NuxtLink>
      </div>
    </section>

    <!-- Investigation -->
    <section v-else-if="game" class="board-wrap">
      <header class="hud">
        <NuxtLink to="/" class="back-link light">← City</NuxtLink>
        <span class="goal-line">🎯 Find the killer and the weapon</span>
        <span class="meter" :title="`${game.questions_left} questions left`" aria-label="Questions left">
          <span v-for="n in game.case.max_questions" :key="n" class="glass" :class="{ used: n > game.questions_left }">🔍</span>
        </span>
        <span class="clue-count">🧩 {{ game.clues.length }}/{{ game.case.total_clues }}</span>
        <span class="clock" aria-hidden="true">🕛 {{ clockText }}</span>
        <BrainChip />
      </header>

      <div class="layout">
        <!-- Map -->
        <aside class="map" aria-label="Mansion floor plan">
          <h2>Floor plan</h2>
          <div class="rooms">
            <button v-for="room in game.case.rooms" :key="room.id" class="room" :class="{ searched: game.searched.includes(room.id), active: scene === 'room' && currentRoom === room.id }"
              @click="openRoom(room.id)">
              <span class="room-emoji">{{ ROOM_EMOJI[room.id] || '🚪' }}</span>
              <span>{{ room.name }}</span>
              <small>{{ game.searched.includes(room.id) ? 'searched ✓' : 'not searched' }}</small>
            </button>
          </div>
          <button class="btn small secondary files-btn" @click="scene = 'files'; sound.play('mystery.files')">🗂️ Case files</button>
        </aside>

        <!-- Scene -->
        <section class="scene" :class="scene">
          <div v-if="scene === 'intro'" class="intro-scene">
            <p class="memo">{{ game.case.intro }}</p>
            <p class="hint light">Click a room to search it, a suspect to question them, or open the case files.</p>
          </div>

          <div v-else-if="scene === 'room' && room" class="room-scene">
            <h2>{{ ROOM_EMOJI[room.id] }} {{ room.name }}</h2>
            <div class="flashlight" :class="{ sweeping: busy }"></div>
            <p v-for="(line, i) in roomLines" :key="i" class="room-line" :class="line.who">{{ line.who === 'clue' ? '🧩 ' : '' }}{{ line.text }}</p>
            <button class="btn sun" :disabled="busy" @click="search">{{ game.searched.includes(room.id) ? 'Search again' : '🔦 Search the room' }}</button>
          </div>

          <div v-else-if="scene === 'talk' && suspect" class="talk-scene">
            <div class="spotlight" aria-hidden="true"></div>
            <div class="portrait" :class="{ nervous }">{{ FACE[suspect.id] }}</div>
            <h2>{{ suspect.name }} <small>{{ suspect.role }}</small></h2>
            <p class="alibi">Alibi: “{{ suspect.alibi }}”</p>
            <div class="speech" aria-live="polite">
              <p v-for="(line, i) in talkLines" :key="i" :class="line.who === 'detective' ? 'me' : 'them'">{{ line.text }}</p>
              <p v-if="streaming" class="them live">{{ streamText }}<span class="caret">▌</span></p>
            </div>
            <div class="chips">
              <button v-for="c in CHIPS" :key="c" class="chip" @click="question = c">{{ c }}</button>
            </div>
            <form class="ask" @submit.prevent="ask">
              <label class="sr-only" for="q">Your question</label>
              <input id="q" v-model="question" maxlength="200" placeholder="Ask a question…" :disabled="busy || game.questions_left === 0">
              <span class="count">{{ question.length }}/200</span>
              <button class="btn" :disabled="busy || !question.trim() || game.questions_left === 0">Ask</button>
            </form>
          </div>

          <div v-else-if="scene === 'files'" class="files-scene">
            <h2>🗂️ Case files</h2>
            <p class="hint light">Search the police notes, guest list, camera log, the will and more.</p>
            <div class="memos">
              <div v-for="(line, i) in fileLines" :key="i" class="memo" :class="line.who">
                <strong v-if="line.who === 'detective'">You searched:</strong> {{ line.text }}
                <small v-if="line.sources">📎 {{ line.sources.join(' · ') }}</small>
              </div>
            </div>
            <form class="ask" @submit.prevent="consult">
              <label class="sr-only" for="fq">Search the files</label>
              <input id="fq" v-model="fileQuestion" maxlength="200" placeholder="e.g. What does the stairs camera show?" :disabled="busy">
              <button class="btn" :disabled="busy || !fileQuestion.trim()">Search</button>
            </form>
          </div>
        </section>

        <!-- Notebook -->
        <aside class="notebook" aria-label="Detective notebook">
          <h2>📓 Notebook</h2>
          <ol class="clues">
            <li v-for="c in game.clues" :key="c.id" class="clue-card">{{ c.text }}</li>
            <li v-if="!game.clues.length" class="empty">No clues yet. Search the rooms!</li>
          </ol>
          <button class="btn small secondary" @click="showBoard = true">📌 Evidence board</button>
        </aside>
      </div>

      <footer class="lineup" aria-label="Suspects">
        <button v-for="s in game.case.suspects" :key="s.id" class="polaroid" :class="{ active: scene === 'talk' && currentSuspect === s.id }" @click="openSuspect(s.id)">
          <span class="face">{{ FACE[s.id] }}</span>
          <span class="name">{{ s.name }}</span>
          <small>{{ s.role }}</small>
        </button>
        <button class="btn coral accuse-btn" :disabled="busy || game.status !== 'investigating'" @click="openAccuse">⚖️ ACCUSE</button>
      </footer>
    </section>

    <!-- Accuse panel -->
    <div v-if="accusing && game" class="modal" role="dialog" aria-modal="true" aria-label="Make an accusation">
      <div class="modal-card">
        <h2>J'accuse!</h2>
        <p>Who did it, and with what?</p>
        <div class="pick-row">
          <button v-for="s in game.case.suspects" :key="s.id" class="pick" :class="{ on: pickSuspect === s.id }" @click="pickSuspect = s.id; sound.play('ui.tap')">{{ FACE[s.id] }}<br>{{ s.name }}</button>
        </div>
        <div class="pick-row">
          <button v-for="w in game.case.weapons" :key="w.id" class="pick weapon" :class="{ on: pickWeapon === w.id }" @click="pickWeapon = w.id; sound.play('ui.tap')">{{ WEAPON_EMOJI[w.id] }}<br>{{ w.name }}</button>
        </div>
        <div class="actions">
          <button class="btn coral" :disabled="!pickSuspect || !pickWeapon || busy" @click="accuse">Accuse!</button>
          <button class="btn secondary" @click="accusing = false">Not yet</button>
        </div>
      </div>
    </div>

    <!-- Are you sure? -->
    <div v-if="game?.pending_accusation && phase !== 'verdict'" class="modal" role="dialog" aria-modal="true" aria-label="Are you sure?">
      <div class="modal-card sure">
        <h2>Are you sure, Detective?</h2>
        <p>You accuse <strong>{{ nameOf(game.pending_accusation.suspect) }}</strong> with the <strong>{{ weaponOf(game.pending_accusation.weapon) }}</strong>.</p>
        <div class="evidence">
          <strong>Your evidence ({{ game.clues.length }} clues):</strong>
          <ul><li v-for="c in game.clues" :key="c.id">{{ c.text }}</li></ul>
          <p v-if="!game.clues.length" class="hint">You haven't found any clues yet…</p>
        </div>
        <div class="actions">
          <button class="btn coral" :disabled="busy" @click="confirm(true)">I'm sure</button>
          <button class="btn secondary" :disabled="busy" @click="confirm(false)">Let me look again</button>
        </div>
      </div>
    </div>

    <!-- Verdict -->
    <div v-if="phase === 'verdict' && game" class="verdict" role="dialog" aria-modal="true" aria-label="Verdict">
      <div class="spot-sweep" aria-hidden="true"></div>
      <div class="accused">{{ FACE[game.accusation?.suspect || pickSuspect] }}</div>
      <div v-if="verdictShown" class="verdict-card pop-in" :class="game.status">
        <div class="stamp-big">{{ game.status === 'won' ? 'CASE CLOSED' : 'TRAIL WENT COLD' }}</div>
        <p>{{ verdictLine }}</p>
        <button class="btn sun" @click="showResults = true">See my shift report</button>
      </div>
    </div>

    <EvidenceBoard v-if="showBoard && game" :game="game" :faces="FACE" @close="showBoard = false" />
    <ShiftResults v-if="showResults && game" game="mystery" :title="game.status === 'won' ? 'Case closed!' : 'The case went cold'"
      :message="verdictLine" :before="before" @again="restart" />
  </div>
</template>

<script setup lang="ts">
import gsap from 'gsap'

const FACE: Record<string, string> = { s1: '👵🏽', s2: '👨🏻‍🍳', s3: '👨🏻‍⚕️', s4: '🧑🏽', s5: '👮🏾‍♀️' }
const ROOM_EMOJI: Record<string, string> = { r1: '📚', r2: '🍲', r3: '🪴', r4: '🖋️' }
const WEAPON_EMOJI: Record<string, string> = { w1: '🕯️', w2: '🗡️', w3: '🪢', w4: '☕' }
const CHIPS = ['Where were you at midnight?', 'What did you see tonight?', 'Did you argue with Mr. Moon?', 'Who had a key to the study?']
const STORE = 'gigsy.mystery.game'

const sound = useSound()
const toast = useToast()
const phase = ref<'cold' | 'play' | 'verdict'>('cold')
const game = ref<any>(null)
const before = ref<any>(null)
const busy = ref(false)
const scene = ref<'intro' | 'room' | 'talk' | 'files'>('intro')
const currentRoom = ref('')
const currentSuspect = ref('')
const question = ref('')
const fileQuestion = ref('')
const streaming = ref(false)
const streamText = ref('')
const nervous = ref(false)
const accusing = ref(false)
const pickSuspect = ref('')
const pickWeapon = ref('')
const verdictShown = ref(false)
const showResults = ref(false)
const showBoard = ref(false)
const flash = ref(false)
const typed = ref('')
const resumeId = ref('')
let warnedLow = false

const room = computed(() => game.value?.case.rooms.find((r: any) => r.id === currentRoom.value))
const suspect = computed(() => game.value?.case.suspects.find((s: any) => s.id === currentSuspect.value))
const roomLines = computed(() => (game.value?.history || []).filter((h: any) => h.room === currentRoom.value))
const talkLines = computed(() => (game.value?.history || []).filter((h: any) => h.suspect === currentSuspect.value).slice(-8))
const fileLines = computed(() => (game.value?.history || []).filter((h: any) => h.files).slice(-8))
const verdictLine = computed(() => [...(game.value?.history || [])].reverse().find((h: any) => h.who === 'verdict')?.text || '')
const clockText = computed(() => {
  const used = game.value?.questions_used || 0
  return `12:${String(used * 5).padStart(2, '0')}`
})
const nameOf = (id: string) => game.value?.case.suspects.find((s: any) => s.id === id)?.name
const weaponOf = (id: string) => game.value?.case.weapons.find((w: any) => w.id === id)?.name?.toLowerCase()

function storeId(id: string | null) {
  try { id ? localStorage.setItem(STORE, id) : localStorage.removeItem(STORE) } catch { /* ignore */ }
}

function typeIntro() {
  const text = 'A stormy night. A birthday dinner. And at the stroke of midnight… a mystery.'
  let i = 0
  const timer = setInterval(() => {
    typed.value = text.slice(0, ++i)
    if (i % 3 === 0) sound.play('mystery.type')
    if (i >= text.length) clearInterval(timer)
  }, 45)
}

function thunder() {
  flash.value = true
  sound.play('mystery.thunder', { caption: '⚡ Thunder' })
  setTimeout(() => { flash.value = false }, 260)
}

async function loadPassport() { try { before.value = await api('/api/me/passport') } catch { before.value = null } }

async function takeCase() {
  busy.value = true
  try {
    await loadPassport()
    game.value = await api('/api/games/mystery/games', { body: {} })
    storeId(game.value.id)
    phase.value = 'play'
    scene.value = 'intro'
    warnedLow = false
    sound.play('ui.door')
  } catch (e) { toast.fail(e) }
  busy.value = false
}

async function resume() {
  busy.value = true
  try {
    await loadPassport()
    game.value = await api(`/api/games/mystery/games/${resumeId.value}`)
    if (game.value.status !== 'investigating') { storeId(null); resumeId.value = ''; game.value = null; toast.show('That case is already closed. Take a new one!'); }
    else { phase.value = 'play'; sound.play('ui.door') }
  } catch { storeId(null); resumeId.value = '' }
  busy.value = false
}

function restart() {
  showResults.value = false
  verdictShown.value = false
  game.value = null
  phase.value = 'cold'
  pickSuspect.value = ''
  pickWeapon.value = ''
  takeCase()
}

function openRoom(id: string) { currentRoom.value = id; scene.value = 'room'; sound.play('mystery.creak') }
function openSuspect(id: string) { currentSuspect.value = id; scene.value = 'talk'; sound.play('mystery.creak') }

async function search() {
  busy.value = true
  sound.play('mystery.search')
  const before = game.value.clues.length
  try {
    game.value = await api(`/api/games/mystery/games/${game.value.id}/search`, { body: { room: currentRoom.value } })
    const found = game.value.clues.length - before
    if (found > 0) {
      sound.play('mystery.clue', { caption: `🧩 ${found} new clue${found > 1 ? 's' : ''}!` })
      await nextTick()
      gsap.from('.clue-card:nth-last-child(-n+' + found + ')', { x: -280, y: -40, rotate: -12, opacity: 0, duration: 0.6, stagger: 0.15, ease: 'back.out(1.6)' })
    }
  } catch (e) { toast.fail(e) }
  busy.value = false
}

async function ask() {
  const text = question.value.trim()
  if (!text) return
  busy.value = true
  streaming.value = true
  streamText.value = ''
  let lastTick = 0
  sound.duck(2500)
  try {
    await apiStream(`/api/games/mystery/games/${game.value.id}/ask`, { suspect: currentSuspect.value, question: text }, (event) => {
      if (event.type === 'token') {
        streamText.value += event.text
        const now = performance.now()
        if (now - lastTick > 90) { sound.play('mystery.type'); lastTick = now }
        if (Math.random() < 0.08) { nervous.value = true; setTimeout(() => (nervous.value = false), 400) }
      } else if (event.type === 'replace') {
        streamText.value = event.text
      } else if (event.type === 'error') {
        toast.show(event.message, 'error')
      } else if (event.type === 'done') {
        game.value = event.game
      }
    })
    question.value = ''
    if (game.value.questions_left <= 3 && !warnedLow) { warnedLow = true; sound.play('mystery.time_low', { caption: '⏳ Only a few questions left!' }) }
  } catch (e) { toast.fail(e) }
  streaming.value = false
  busy.value = false
}

async function consult() {
  busy.value = true
  sound.play('mystery.files')
  try {
    game.value = await api(`/api/games/mystery/games/${game.value.id}/files`, { body: { question: fileQuestion.value } })
    const last = game.value.history[game.value.history.length - 1]
    if (last?.text?.startsWith('No record')) sound.play('mystery.no_file')
    fileQuestion.value = ''
  } catch (e) { toast.fail(e) }
  busy.value = false
}

function openAccuse() { accusing.value = true; sound.play('ui.open') }

async function accuse() {
  busy.value = true
  try {
    game.value = await api(`/api/games/mystery/games/${game.value.id}/accuse`, { body: { suspect: pickSuspect.value, weapon: pickWeapon.value } })
    accusing.value = false
    sound.duck(4000)
    sound.play('mystery.suspense', { caption: '🎻 Suspense…' })
  } catch (e) { toast.fail(e) }
  busy.value = false
}

async function confirm(sure: boolean) {
  busy.value = true
  try {
    const result = await api(`/api/games/mystery/games/${game.value.id}/confirm`, { body: { confirmed: sure } })
    if (!sure) { game.value = result; busy.value = false; return }
    phase.value = 'verdict'
    game.value = { ...result, pending_accusation: null }
    storeId(null)
    thunder()
    setTimeout(() => {
      verdictShown.value = true
      sound.play(result.status === 'won' ? 'mystery.solved' : 'mystery.wrong', { caption: result.status === 'won' ? '🎺 Case closed!' : '🎻 Dun-dun-duuun' })
      if (result.status === 'won') import('canvas-confetti').then((m) => m.default({ particleCount: 140, spread: 80, colors: ['#f5e6c8', '#d8c39a', '#ffffff'] }))
    }, 1800)
  } catch (e) { toast.fail(e) }
  busy.value = false
}

onMounted(() => {
  sound.music('music.mansion')
  try { resumeId.value = localStorage.getItem(STORE) || '' } catch { resumeId.value = '' }
  typeIntro()
  setTimeout(thunder, 900)
})
onBeforeUnmount(() => sound.music(null))
</script>

<style scoped>
.mansion { min-height: calc(100vh - 64px); color: #f1ecff; background: radial-gradient(ellipse at top, #3b3470 0%, #1b1838 55%, #0f0d22 100%); position: relative; overflow: hidden; font-family: var(--font-body); }
.rain { position: absolute; inset: 0; pointer-events: none; opacity: 0.18; background-image: linear-gradient(transparent 0 70%, rgba(200, 210, 255, 0.9) 70% 100%); background-size: 2px 26px; animation: rain 0.6s linear infinite; }
@keyframes rain { to { background-position: 0 26px; } }
.lightning { position: fixed; inset: 0; background: rgba(230, 235, 255, 0.55); z-index: 5; pointer-events: none; }
.cold { position: relative; z-index: 2; text-align: center; padding: 5rem 1rem; display: flex; flex-direction: column; align-items: center; gap: 0.8rem; }
.window { font-size: 5rem; filter: drop-shadow(0 0 30px #ffd86b); }
.typed { font-family: 'Special Elite', monospace; font-size: 1.25rem; min-height: 1.6em; max-width: 640px; }
.title { font-family: 'Playfair Display', serif; font-size: clamp(2.4rem, 7vw, 4.6rem); letter-spacing: 0.08em; color: #f5e6c8; text-shadow: 0 0 24px rgba(255, 216, 107, 0.4); }
.sub { margin: 0; }
.actions { display: flex; gap: 0.7rem; flex-wrap: wrap; justify-content: center; margin-top: 1rem; }
.board-wrap { position: relative; z-index: 2; padding: 0.8rem 1rem 1rem; }
.hud { display: flex; align-items: center; gap: 0.8rem; flex-wrap: wrap; margin-bottom: 0.8rem; }
.light { color: #f1ecff; }
.meter { display: inline-flex; gap: 1px; background: rgba(0, 0, 0, 0.3); padding: 0.2em 0.5em; border-radius: 999px; }
.glass { font-size: 0.95rem; transition: opacity 0.3s, filter 0.3s; }
.glass.used { opacity: 0.2; filter: grayscale(1); }
.clue-count, .clock { font-weight: 800; background: rgba(0, 0, 0, 0.3); padding: 0.25em 0.7em; border-radius: 999px; font-family: 'Special Elite', monospace; }
.layout { display: grid; grid-template-columns: 220px 1fr 280px; gap: 0.9rem; }
.map, .notebook, .scene { background: rgba(20, 18, 45, 0.75); border: 1px solid rgba(255, 255, 255, 0.12); border-radius: 18px; padding: 0.9rem; }
.map h2, .notebook h2 { font-size: 1.05rem; font-family: 'Playfair Display', serif; color: #f5e6c8; }
.rooms { display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; }
.room { display: flex; flex-direction: column; align-items: center; gap: 0.2rem; padding: 0.6rem 0.3rem; border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.15); background: rgba(0, 0, 0, 0.45); color: #cfc8ee; filter: blur(0.3px) brightness(0.7); transition: all 0.25s; }
.room.searched { filter: none; background: rgba(255, 216, 107, 0.16); color: #fff; }
.room.active { outline: 2px solid #ffd86b; filter: none; }
.room-emoji { font-size: 1.6rem; }
.room small { font-size: 0.7rem; opacity: 0.75; }
.files-btn { margin-top: 0.8rem; width: 100%; }
.scene { min-height: 420px; position: relative; overflow: hidden; }
.memo { font-family: 'Special Elite', monospace; background: #f4ecd8; color: #2b2418; padding: 0.9rem 1rem; border-radius: 6px; transform: rotate(-0.4deg); box-shadow: 0 6px 18px rgba(0, 0, 0, 0.35); }
.memo.detective { background: #e6e9f5; transform: rotate(0.4deg); }
.memo small { display: block; margin-top: 0.4rem; opacity: 0.7; }
.memos { display: flex; flex-direction: column; gap: 0.6rem; max-height: 300px; overflow-y: auto; margin-bottom: 0.8rem; }
.room-scene h2, .files-scene h2, .talk-scene h2 { font-family: 'Playfair Display', serif; color: #f5e6c8; }
.flashlight { position: absolute; inset: 0; pointer-events: none; background: radial-gradient(circle 120px at -20% 50%, rgba(255, 240, 180, 0.35), transparent 70%); }
.flashlight.sweeping { animation: sweep 1.2s ease-in-out infinite; }
@keyframes sweep { 0% { background-position: 0 0; background: radial-gradient(circle 120px at 0% 40%, rgba(255, 240, 180, 0.4), transparent 70%); } 50% { background: radial-gradient(circle 120px at 100% 60%, rgba(255, 240, 180, 0.4), transparent 70%); } 100% { background: radial-gradient(circle 120px at 0% 40%, rgba(255, 240, 180, 0.4), transparent 70%); } }
.room-line { margin: 0.4rem 0; }
.room-line.narrator { font-style: italic; opacity: 0.85; }
.room-line.clue { background: #f4ecd8; color: #2b2418; padding: 0.5em 0.8em; border-radius: 6px; font-family: 'Special Elite', monospace; }
.talk-scene { display: flex; flex-direction: column; align-items: center; text-align: center; }
.spotlight { position: absolute; inset: 0; background: radial-gradient(ellipse 220px 260px at 50% 25%, rgba(255, 244, 200, 0.22), transparent 70%); pointer-events: none; }
.portrait { font-size: 5rem; background: #fff; border-radius: 6px; padding: 0.3rem 0.6rem 1.2rem; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5); transform: rotate(-2deg); transition: transform 0.2s; position: relative; }
.portrait.nervous { animation: shake 0.3s; }
.talk-scene small { font-size: 0.85rem; color: #cfc8ee; font-family: var(--font-body); }
.alibi { font-size: 0.9rem; opacity: 0.8; margin: 0.2rem 0 0.6rem; }
.speech { width: 100%; max-height: 220px; overflow-y: auto; display: flex; flex-direction: column; gap: 0.4rem; text-align: left; }
.speech p { margin: 0; padding: 0.5em 0.8em; border-radius: 12px; max-width: 85%; }
.speech .me { align-self: flex-end; background: #4b3f8f; }
.speech .them { align-self: flex-start; background: #f4ecd8; color: #2b2418; font-family: 'Special Elite', monospace; }
.caret { animation: pulse 0.8s infinite; }
.chips { display: flex; flex-wrap: wrap; gap: 0.4rem; justify-content: center; margin: 0.6rem 0; }
.chip { border: 1px solid rgba(255, 255, 255, 0.3); background: rgba(255, 255, 255, 0.08); color: #f1ecff; border-radius: 999px; padding: 0.3em 0.8em; font-size: 0.85rem; }
.ask { display: flex; gap: 0.5rem; width: 100%; align-items: center; }
.ask input { flex: 1; min-height: 44px; border-radius: 12px; border: none; padding: 0 0.8rem; background: #f4ecd8; color: #2b2418; font-family: 'Special Elite', monospace; }
.count { font-size: 0.75rem; opacity: 0.7; }
.clues { list-style: none; padding: 0; margin: 0 0 0.8rem; display: flex; flex-direction: column; gap: 0.5rem; max-height: 360px; overflow-y: auto; }
.clue-card { background: #f4ecd8; color: #2b2418; padding: 0.55em 0.7em; border-radius: 4px; font-family: 'Special Elite', monospace; font-size: 0.85rem; box-shadow: 0 4px 10px rgba(0, 0, 0, 0.35); }
.clue-card:nth-child(odd) { transform: rotate(-0.8deg); }
.clue-card:nth-child(even) { transform: rotate(0.8deg); }
.empty { opacity: 0.7; font-style: italic; }
.lineup { display: flex; gap: 0.7rem; margin-top: 0.9rem; align-items: stretch; flex-wrap: wrap; }
.polaroid { background: #fff; color: #2b2418; border: none; border-radius: 4px; padding: 0.4rem 0.5rem 0.6rem; display: flex; flex-direction: column; align-items: center; width: 118px; box-shadow: 0 6px 16px rgba(0, 0, 0, 0.45); transition: transform 0.15s; }
.polaroid:hover { transform: translateY(-4px) rotate(-2deg); }
.polaroid.active { outline: 3px solid #ffd86b; }
.face { font-size: 2.4rem; }
.name { font-weight: 800; font-size: 0.85rem; }
.polaroid small { font-size: 0.7rem; color: #6b6255; }
.accuse-btn { margin-left: auto; font-size: 1.3rem; padding: 0 1.6em; }
.modal { position: fixed; inset: 0; z-index: 40; background: rgba(5, 4, 15, 0.75); display: grid; place-items: center; padding: 1rem; }
.modal-card { background: #f4ecd8; color: #2b2418; border-radius: 12px; padding: 1.4rem; width: min(760px, 100%); box-shadow: 0 20px 60px rgba(0, 0, 0, 0.6); }
.modal-card h2 { font-family: 'Playfair Display', serif; font-size: 1.8rem; }
.pick-row { display: flex; gap: 0.5rem; flex-wrap: wrap; margin: 0.6rem 0; }
.pick { flex: 1; min-width: 110px; padding: 0.6rem; border-radius: 10px; border: 2px solid #d4c7a6; background: #fff; font-weight: 800; font-size: 0.85rem; }
.pick.on { border-color: #c0392b; background: #ffe9e5; transform: scale(1.04); }
.evidence { background: #fff; border-radius: 8px; padding: 0.7rem 1rem; max-height: 220px; overflow-y: auto; font-size: 0.9rem; }
.verdict { position: fixed; inset: 0; z-index: 45; background: #000; display: grid; place-items: center; }
.spot-sweep { position: absolute; inset: 0; background: radial-gradient(circle 160px at 50% 45%, rgba(255, 244, 200, 0.35), transparent 70%); animation: spot 1.6s ease-out; }
@keyframes spot { 0% { background-position: -40vw 0; opacity: 0.4; } 100% { opacity: 1; } }
.accused { font-size: 7rem; position: absolute; top: 22%; animation: pop 0.6s ease-out 1s both; }
.verdict-card { position: relative; margin-top: 16rem; text-align: center; max-width: 560px; padding: 1rem; color: #fff; }
.stamp-big { display: inline-block; font-family: 'Playfair Display', serif; font-size: 2.6rem; border: 6px double; padding: 0.2em 0.5em; transform: rotate(-8deg); margin-bottom: 1rem; }
.verdict-card.won .stamp-big { color: #ff5b4f; border-color: #ff5b4f; }
.verdict-card.lost .stamp-big { color: #9aa3b5; border-color: #9aa3b5; }
@media (max-width: 1000px) { .layout { grid-template-columns: 1fr; } .accuse-btn { margin-left: 0; width: 100%; } }
</style>
