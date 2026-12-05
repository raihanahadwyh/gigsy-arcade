<template>
  <div class="kitchen" :class="{ lit }">
    <section v-if="phase === 'cold'" class="cold">
      <div class="lights" aria-hidden="true"><span v-for="n in 5" :key="n" class="bulb" :style="{ animationDelay: n * 0.15 + 's' }">💡</span></div>
      <div class="printer" aria-hidden="true"><div class="ticket-print">ORDER UP!</div></div>
      <h1 class="title">FRIDGE WARS</h1>
      <p>You are the <strong>Head Chef</strong>. Your crew is ready: Inspector Ina, Chef Arif, Dr. Nutri and Critic Coco.</p>
      <div class="actions">
        <button class="btn sun" @click="startShift">🔥 Start your shift</button>
        <NuxtLink to="/" class="btn secondary">← Back to Gigsy City</NuxtLink>
      </div>
    </section>

    <section v-else class="wrap">
      <header class="hud">
        <NuxtLink to="/" class="back-link">← City</NuxtLink>
        <span class="goal-line">🎯 Serve a safe dish the critic loves</span>
        <span class="chip-hud">Redos {{ job?.result?.redos ?? redosSoFar }}/2</span>
        <span class="chip-hud stars">{{ '⭐'.repeat(starsShown) }}{{ '☆'.repeat(10 - starsShown) }}</span>
        <span class="chip-hud status" :class="kitchenStatus">● {{ kitchenStatusText }}</span>
        <BrainChip />
      </header>

      <div v-if="phase === 'order'" class="order-layout">
        <div class="fridge" aria-label="The fridge">
          <div class="fridge-door" aria-hidden="true">🧊</div>
          <h2>The fridge</h2>
          <div class="shelves">
            <button v-for="f in FRIDGE" :key="f.name" class="food" :class="{ picked: counter.includes(f.name) }" :aria-pressed="counter.includes(f.name)" @click="toggle(f.name)">
              <span class="food-emoji">{{ f.emoji }}</span><span>{{ f.name }}</span>
            </button>
          </div>
        </div>

        <div class="counter-area">
          <h2>Prep counter <small>({{ counter.length }}/12)</small></h2>
          <div class="counter">
            <TransitionGroup name="drop">
              <button v-for="item in counter" :key="item" class="on-counter" @click="toggle(item)" :title="`Remove ${item}`">{{ emojiFor(item) }} {{ item }} ✕</button>
            </TransitionGroup>
            <span v-for="n in Math.max(0, 6 - counter.length)" :key="'slot' + n" class="slot" aria-hidden="true"></span>
          </div>
          <form class="sticky" @submit.prevent="addOwn">
            <label for="own">✏️ Add your own ingredient</label>
            <div class="row">
              <input id="own" v-model="own" maxlength="30" placeholder="e.g. sweet corn">
              <button class="btn small" :disabled="!own.trim() || counter.length >= 12">＋</button>
            </div>
          </form>
          <button class="btn coral cook-btn" :disabled="!counter.length || busy" @click="cook">🔥 COOK!</button>
        </div>

        <aside class="ticket" aria-label="Order ticket">
          <div class="ticket-head">🧾 ORDER #{{ ticketNo }}</div>
          <p><strong>{{ customer.name }}</strong></p>
          <p>Table for <strong>{{ servings }}</strong></p>
          <div class="stepper">
            <button class="btn small secondary" :disabled="servings <= 1" @click="servings--; sound.play('ui.tap')">➖</button>
            <span>{{ servings }}</span>
            <button class="btn small secondary" :disabled="servings >= 6" @click="servings++; sound.play('ui.tap')">➕</button>
          </div>
          <p><strong>Allergies:</strong></p>
          <div class="allergies">
            <button v-for="a in ALLERGENS" :key="a" class="allergy" :class="{ on: allergies.includes(a) }" :aria-pressed="allergies.includes(a)" @click="toggleAllergy(a)">
              {{ allergies.includes(a) ? '⚠️' : '' }} {{ a }}
            </button>
          </div>
          <button class="btn small secondary" @click="newCustomer">New customer</button>
        </aside>
      </div>

      <div v-else class="line-layout">
        <div class="kitchen-line" aria-label="Kitchen line">
          <div v-for="st in STATIONS" :key="st.who" class="station" :class="{ active: activeWho === st.who, done: doneWho.includes(st.who) }">
            <div class="crew" aria-hidden="true">{{ st.emoji }}</div>
            <div class="badge">{{ st.name }}</div>
            <div class="prop" aria-hidden="true" :class="{ cooking: st.who === 'chef' && activeWho === 'chef' }">{{ st.prop }}</div>
            <p class="bubble" v-if="lastLine(st.who)">{{ lastLine(st.who) }}</p>
          </div>
          <div class="bin" aria-hidden="true">🗑️</div>
        </div>
        <div class="progress-bar" aria-hidden="true"><span :style="{ width: progressPct + '%' }"></span></div>
        <ol class="ticker" aria-live="polite">
          <li v-for="(p, i) in job?.progress || []" :key="i" class="pop-in">{{ p.text }}</li>
        </ol>

        <div v-if="phase === 'result'" class="result">
          <div v-if="outcome === 'refused_allergy'" class="stop pop-in">
            <div class="stop-sign">STOP</div>
            <h2>Safety first! 🛡️</h2>
            <p>{{ job.result.reason }}</p>
            <p class="ok-text">Catching an allergen is a win in a real kitchen. You earned a Safety First badge!</p>
          </div>
          <div v-else-if="outcome === 'served'" class="served">
            <div class="critic-card pop-in">
              <span class="coco" aria-hidden="true">🧐</span>
              <div class="score">{{ starsShown }}/10</div>
              <p>“{{ job.result.dish.verdict.comment }}”</p>
            </div>
            <div class="plate">
              <div class="cloche" :class="{ lifted: clocheUp }" aria-hidden="true">🛎️</div>
              <article v-if="clocheUp" class="recipe pop-in">
                <h2>{{ job.result.dish.recipe.title }}</h2>
                <h3>Ingredients</h3>
                <ul><li v-for="(i, n) in job.result.dish.recipe.ingredients" :key="n">{{ i }}</li></ul>
                <h3>Steps</h3>
                <ol><li v-for="(s, n) in job.result.dish.recipe.steps" :key="n">{{ s }}</li></ol>
                <p class="tip">🥦 Dr. Nutri: {{ job.result.dish.nutrition.tip }} (about {{ job.result.dish.nutrition.calories_per_serving }} kcal per serving)</p>
                <button class="btn small secondary" @click="saveRecipe">📖 Add to my cookbook</button>
              </article>
            </div>
          </div>
          <div v-else class="refused pop-in">
            <h2>Not served today 🍽️</h2>
            <p>{{ job?.result?.reason }}</p>
          </div>
          <p v-if="job?.status === 'done'" class="rate">How did your crew do?
            <button class="btn small secondary" :class="{ chosen: job.feedback === 'up' }" aria-label="Thumbs up" @click="rate('up')">👍</button>
            <button class="btn small secondary" :class="{ chosen: job.feedback === 'down' }" aria-label="Thumbs down" @click="rate('down')">👎</button>
          </p>
          <div class="actions">
            <button class="btn sun" @click="showResults = true">See my shift report</button>
            <button class="btn secondary" @click="reset">Cook another dish</button>
          </div>
        </div>
      </div>

      <LeaderboardPanel game="kitchen" compact class="side-board" />
    </section>

    <ShiftResults v-if="showResults" game="kitchen" :title="outcome === 'served' ? 'Order up!' : outcome === 'refused_allergy' ? 'Safety first!' : 'Kitchen closed'"
      :message="resultMessage" :before="before" @again="reset" />
  </div>
</template>

<script setup lang="ts">
const FRIDGE = [
  { name: 'rice', emoji: '🍚' }, { name: 'egg', emoji: '🥚' }, { name: 'chicken', emoji: '🍗' }, { name: 'tofu', emoji: '🧈' },
  { name: 'noodles', emoji: '🍜' }, { name: 'spinach', emoji: '🥬' }, { name: 'carrot', emoji: '🥕' }, { name: 'broccoli', emoji: '🥦' },
  { name: 'tomato', emoji: '🍅' }, { name: 'onion', emoji: '🧅' }, { name: 'potato', emoji: '🥔' }, { name: 'cheese', emoji: '🧀' },
  { name: 'milk', emoji: '🥛' }, { name: 'bread', emoji: '🍞' }, { name: 'fish', emoji: '🐟' }, { name: 'prawns', emoji: '🦐' },
  { name: 'peanuts', emoji: '🥜' }, { name: 'corn', emoji: '🌽' }, { name: 'mushroom', emoji: '🍄' }, { name: 'beans', emoji: '🫘' },
]
const ALLERGENS = ['peanut', 'tree nut', 'dairy', 'egg', 'gluten', 'fish', 'shellfish', 'soy', 'sesame']
const CUSTOMERS = [
  { name: 'Aunty Mei', allergies: ['peanut'], servings: 2 }, { name: 'Uncle Raj', allergies: ['dairy'], servings: 3 },
  { name: 'Little Aisha', allergies: ['egg'], servings: 1 }, { name: 'Coach Tan', allergies: ['shellfish'], servings: 4 },
  { name: 'Grandpa Lee', allergies: [], servings: 2 }, { name: 'Ms. Kavitha', allergies: ['gluten'], servings: 2 },
]
const STATIONS = [
  { who: 'inspector', name: 'Inspector Ina', emoji: '🕵🏽‍♀️', prop: '🚪' },
  { who: 'chef', name: 'Chef Arif', emoji: '👨🏽‍🍳', prop: '🍳' },
  { who: 'nutritionist', name: 'Dr. Nutri', emoji: '👩🏻‍🔬', prop: '📋' },
  { who: 'critic', name: 'Critic Coco', emoji: '🧐', prop: '🍴' },
]
const sound = useSound()
const toast = useToast()
const phase = ref<'cold' | 'order' | 'cooking' | 'result'>('cold')
const lit = ref(false)
const counter = ref<string[]>([])
const own = ref('')
const allergies = ref<string[]>([])
const servings = ref(2)
const customer = ref(CUSTOMERS[0])
const ticketNo = ref(100 + Math.floor(Math.random() * 900))
const job = ref<any>(null)
const before = ref<any>(null)
const busy = ref(false)
const starsShown = ref(0)
const clocheUp = ref(false)
const showResults = ref(false)
let poller: ReturnType<typeof setInterval> | null = null
let seen = 0

const outcome = computed(() => job.value?.result?.outcome)
const redosSoFar = computed(() => (job.value?.progress || []).filter((p: any) => p.text.startsWith('Back to the kitchen')).length)
const activeWho = computed(() => { const p = job.value?.progress || []; return phase.value === 'cooking' && p.length ? p[p.length - 1].who : '' })
const doneWho = computed(() => [...new Set((job.value?.progress || []).map((p: any) => p.who))] as string[])
const progressPct = computed(() => (phase.value === 'result' ? 100 : Math.min(95, (job.value?.progress?.length || 0) * 12)))
const kitchenStatus = computed(() => (phase.value === 'cooking' ? (activeWho.value === 'critic' ? 'judging' : 'cooking') : phase.value === 'result' ? 'done' : 'prepping'))
const kitchenStatusText = computed(() => ({ prepping: 'Prepping', cooking: 'Cooking', judging: 'Judging', done: 'Done' } as any)[kitchenStatus.value])
const resultMessage = computed(() => job.value?.result?.outcome === 'served' ? `Critic Coco gave your dish ${job.value.result.dish.verdict.score}/10!` : job.value?.result?.reason || '')

function emojiFor(item: string) { return FRIDGE.find((f) => f.name === item)?.emoji || '📝' }
function lastLine(who: string) { const lines = (job.value?.progress || []).filter((p: any) => p.who === who); return lines.length ? lines[lines.length - 1].text : '' }

function newCustomer() {
  customer.value = CUSTOMERS[Math.floor(Math.random() * CUSTOMERS.length)]
  allergies.value = [...customer.value.allergies]
  servings.value = customer.value.servings
  ticketNo.value = 100 + Math.floor(Math.random() * 900)
  sound.play('ui.open')
}
function toggle(name: string) {
  if (counter.value.includes(name)) { counter.value = counter.value.filter((c) => c !== name); sound.play('kitchen.remove') }
  else if (counter.value.length < 12) { counter.value.push(name); sound.play('kitchen.add', { rate: 0.9 + Math.random() * 0.3 }) }
}
function toggleAllergy(a: string) {
  allergies.value = allergies.value.includes(a) ? allergies.value.filter((x) => x !== a) : [...allergies.value, a]
  sound.play('kitchen.allergy')
}
function addOwn() {
  const text = own.value.trim().toLowerCase()
  if (text && !counter.value.includes(text) && counter.value.length < 12) { counter.value.push(text); sound.play('kitchen.add') }
  own.value = ''
}

async function startShift() {
  lit.value = true
  phase.value = 'order'
  newCustomer()
  try { before.value = await api('/api/me/passport') } catch { before.value = null }
}

function onProgress(lines: any[]) {
  for (const line of lines.slice(seen)) {
    if (line.text.includes('tossed out')) sound.play('kitchen.reject', { caption: '🗑️ Tossed!' })
    else if (line.who === 'chef') sound.play(Math.random() < 0.5 ? 'kitchen.chop' : 'kitchen.whisk')
    else if (line.text.startsWith('Back to the kitchen')) sound.play('kitchen.redo', { caption: '🍳 Back to the kitchen!' })
    else if (line.who === 'critic' && line.text.includes('picks up')) sound.play('kitchen.drumroll')
  }
  seen = lines.length
}

async function cook() {
  busy.value = true
  try {
    job.value = await api('/api/games/kitchen/orders', { body: { ingredients: counter.value, allergies: allergies.value, servings: servings.value } })
    attach()
  } catch (e) { toast.fail(e) }
  busy.value = false
}

function attach() {
  phase.value = 'cooking'
  seen = 0
  sound.play('kitchen.start', { caption: '🔥 Fwoomp!' })
  sound.startEffectLoop('kitchen.sizzle')
  poller = setInterval(poll, 700)
}

async function poll() {
  try {
    job.value = await api(`/api/games/kitchen/orders/${job.value.id}`)
    onProgress(job.value.progress)
    if (job.value.status !== 'cooking') finish()
  } catch (e) {
    if ((e as ApiError).status !== 429) { toast.fail(e); stop() }
  }
}

function stop() { if (poller) clearInterval(poller); poller = null; sound.stopEffectLoop('kitchen.sizzle') }

function finish() {
  stop()
  phase.value = 'result'
  if (job.value.status === 'failed') { toast.show(job.value.result.reason, 'error'); return }
  if (outcome.value === 'served') {
    const score = job.value.result.dish.verdict.score
    starsShown.value = 0
    sound.play('kitchen.drumroll')
    let n = 0
    const timer = setInterval(() => {
      n++
      starsShown.value = n
      sound.play('kitchen.star', { rate: 0.8 + n * 0.08 })
      if (n >= score) {
        clearInterval(timer)
        setTimeout(() => {
          clocheUp.value = true
          sound.play('kitchen.served', { caption: '🛎️ Order up!' })
          import('canvas-confetti').then((m) => m.default({ particleCount: 120, spread: 90, origin: { y: 0.7 } }))
        }, 500)
      }
    }, 220)
  } else if (outcome.value === 'refused_allergy') sound.play('kitchen.safety', { caption: '🛡️ Safety stop' })
  else sound.play('kitchen.refused')
}

async function rate(thumbs: 'up' | 'down') {
  try { job.value = await api(`/api/games/kitchen/orders/${job.value.id}/feedback`, { body: { thumbs } }); sound.play('ui.tap') } catch (e) { toast.fail(e) }
}

function saveRecipe() {
  try {
    const book = JSON.parse(localStorage.getItem('gigsy.cookbook') || '[]')
    book.unshift(job.value.result.dish.recipe)
    localStorage.setItem('gigsy.cookbook', JSON.stringify(book.slice(0, 30)))
    toast.show('Saved to your cookbook on this device!', 'ok')
  } catch { toast.show('Could not save on this device.', 'error') }
}

function reset() {
  showResults.value = false
  job.value = null
  counter.value = []
  starsShown.value = 0
  clocheUp.value = false
  phase.value = 'order'
  newCustomer()
  api('/api/me/passport').then((p) => (before.value = p)).catch(() => {})
}

onMounted(async () => {
  sound.music('music.kitchen')
  try {
    const current = await api('/api/games/kitchen/orders/current')
    if (current.status === 'cooking') {
      lit.value = true
      job.value = current
      before.value = await api('/api/me/passport').catch(() => null)
      attach()
    }
  } catch { /* fresh start */ }
})
onBeforeUnmount(() => { stop(); sound.music(null) })
</script>

<style scoped>
.kitchen { min-height: calc(100vh - 64px); background: #2b2b2b; transition: background 0.6s; color: var(--ink); }
.kitchen.lit { background: repeating-conic-gradient(#fff 0% 25%, #f3e3d3 0% 50%) 0 0 / 48px 48px; }
.cold { text-align: center; padding: 4rem 1rem; color: #fff; }
.lit .cold { color: var(--ink); }
.lights { display: flex; justify-content: center; gap: 1.5rem; font-size: 2rem; }
.bulb { animation: flick 0.6s ease-in both; }
@keyframes flick { 0% { opacity: 0.1; } 40% { opacity: 1; } 55% { opacity: 0.3; } 100% { opacity: 1; } }
.printer { width: 220px; height: 80px; margin: 1.4rem auto 0; background: #444; border-radius: 12px 12px 0 0; position: relative; }
.ticket-print { position: absolute; left: 30px; right: 30px; top: 60px; background: #fff; color: #222; font-family: 'JetBrains Mono', monospace; font-weight: 800; padding: 0.8rem; animation: print 1.4s ease-out 0.4s both; }
@keyframes print { from { transform: translateY(-50px); opacity: 0; } to { transform: translateY(0); opacity: 1; } }
.title { font-family: var(--font-display); font-size: clamp(2.6rem, 7vw, 4.5rem); color: #ff7a29; margin-top: 4rem; text-shadow: 0 4px 0 #b84a0c; }
.actions { display: flex; gap: 0.7rem; justify-content: center; flex-wrap: wrap; margin-top: 1rem; }
.wrap { padding: 0.8rem 1rem 1.5rem; display: grid; grid-template-columns: 1fr 280px; gap: 1rem; align-items: start; }
.hud { grid-column: 1 / -1; display: flex; gap: 0.7rem; align-items: center; flex-wrap: wrap; }
.chip-hud { background: #fff; padding: 0.3em 0.8em; border-radius: 999px; font-weight: 800; box-shadow: 0 2px 0 var(--line); }
.stars { letter-spacing: -2px; }
.status.cooking { color: #e8590c; } .status.judging { color: #7048e8; } .status.done { color: #2b8a3e; }
.order-layout { display: grid; grid-template-columns: 1.2fr 1fr 230px; gap: 0.9rem; }
.fridge { background: linear-gradient(180deg, #e7f5ff, #d0ebff); border: 6px solid #a5d8ff; border-radius: 22px; padding: 0.9rem; position: relative; }
.fridge-door { position: absolute; top: -14px; right: 14px; font-size: 1.6rem; }
.shelves { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.45rem; }
.food { display: flex; flex-direction: column; align-items: center; padding: 0.4rem 0.2rem; border-radius: 12px; border: 2px solid transparent; background: rgba(255, 255, 255, 0.85); font-weight: 700; font-size: 0.8rem; transition: transform 0.1s; }
.food:hover { transform: scale(1.06); }
.food.picked { border-color: var(--mint); background: #e6fcf5; }
.food-emoji { font-size: 1.7rem; }
.counter-area { background: #fff; border-radius: 22px; padding: 0.9rem; box-shadow: var(--shadow); display: flex; flex-direction: column; }
.counter { display: flex; flex-wrap: wrap; gap: 0.4rem; min-height: 120px; background: #f1ece4; border-radius: 14px; padding: 0.6rem; align-content: flex-start; }
.on-counter { border: none; background: #fff; border-radius: 999px; padding: 0.35em 0.8em; font-weight: 800; box-shadow: 0 2px 0 var(--line); }
.slot { width: 70px; height: 34px; border: 2px dashed #d6cbbb; border-radius: 999px; }
.drop-enter-active { animation: pop 0.3s ease-out; }
.sticky { background: #fff3bf; padding: 0.6rem; border-radius: 4px; margin: 0.8rem 0; transform: rotate(-1deg); box-shadow: 0 4px 10px rgba(0, 0, 0, 0.1); }
.sticky label { font-weight: 800; font-size: 0.9rem; }
.sticky .row { display: flex; gap: 0.4rem; margin-top: 0.3rem; }
.sticky input { flex: 1; min-height: 38px; border-radius: 8px; border: 1px solid #e0c96b; padding: 0 0.6rem; }
.cook-btn { font-size: 1.5rem; margin-top: auto; padding: 0.7em; }
.ticket { background: #fff; font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; padding: 0.9rem; border-radius: 4px; box-shadow: var(--shadow); clip-path: polygon(0 0, 100% 0, 100% 96%, 92% 100%, 84% 96%, 76% 100%, 68% 96%, 60% 100%, 52% 96%, 44% 100%, 36% 96%, 28% 100%, 20% 96%, 12% 100%, 4% 96%, 0 100%); padding-bottom: 1.6rem; }
.ticket-head { font-weight: 800; border-bottom: 2px dashed #bbb; padding-bottom: 0.4rem; margin-bottom: 0.4rem; }
.stepper { display: flex; align-items: center; gap: 0.5rem; }
.allergies { display: flex; flex-wrap: wrap; gap: 0.3rem; margin-bottom: 0.6rem; }
.allergy { border: 2px solid var(--line); background: #fff; border-radius: 999px; padding: 0.2em 0.6em; font-size: 0.78rem; font-weight: 700; }
.allergy.on { border-color: #e03131; background: #fff5f5; color: #c92a2a; }
.line-layout { background: rgba(255, 255, 255, 0.92); border-radius: 22px; padding: 1rem; box-shadow: var(--shadow); }
.kitchen-line { display: grid; grid-template-columns: repeat(4, 1fr) 60px; gap: 0.6rem; align-items: end; }
.station { background: #f8f9fa; border-radius: 16px; padding: 0.6rem; text-align: center; border: 3px solid transparent; transition: all 0.3s; min-height: 210px; display: flex; flex-direction: column; align-items: center; }
.station.active { border-color: #ffd43b; background: #fff9db; transform: translateY(-6px); box-shadow: 0 0 0 6px rgba(255, 212, 59, 0.25); }
.station.done { opacity: 1; }
.crew { font-size: 2.6rem; }
.badge { background: var(--ink); color: #fff; border-radius: 999px; padding: 0.15em 0.7em; font-weight: 800; font-size: 0.8rem; }
.prop { font-size: 1.8rem; margin-top: 0.3rem; }
.prop.cooking { animation: flip 0.5s ease-in-out infinite alternate; }
@keyframes flip { from { transform: rotate(-12deg) translateY(0); } to { transform: rotate(12deg) translateY(-8px); } }
.bubble { font-size: 0.78rem; background: #fff; border-radius: 10px; padding: 0.3em 0.5em; margin: 0.4rem 0 0; box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08); }
.bin { font-size: 2rem; text-align: center; }
.progress-bar { height: 10px; background: #eee; border-radius: 999px; margin: 0.8rem 0; overflow: hidden; }
.progress-bar span { display: block; height: 100%; background: linear-gradient(90deg, #ff922b, #fcc419); transition: width 0.5s; }
.ticker { max-height: 140px; overflow-y: auto; font-size: 0.88rem; margin: 0; padding-left: 1.2rem; }
.result { margin-top: 1rem; text-align: center; }
.stop-sign { width: 130px; height: 130px; margin: 0 auto 0.6rem; background: #e03131; color: #fff; font-family: var(--font-display); font-weight: 700; font-size: 2rem; display: grid; place-items: center; clip-path: polygon(30% 0, 70% 0, 100% 30%, 100% 70%, 70% 100%, 30% 100%, 0 70%, 0 30%); }
.served { display: grid; grid-template-columns: 200px 1fr; gap: 1rem; align-items: start; text-align: left; }
.critic-card { background: #fff; border-radius: 16px; padding: 1rem; text-align: center; box-shadow: var(--shadow); }
.coco { font-size: 2.6rem; }
.score { font-family: var(--font-display); font-size: 2.6rem; font-weight: 700; color: #f08c00; }
.plate { position: relative; }
.cloche { font-size: 4rem; text-align: center; transition: transform 0.7s cubic-bezier(.3, 1.6, .6, 1), opacity 0.7s; }
.cloche.lifted { transform: translateY(-40px) rotate(-20deg); opacity: 0.4; }
.recipe { background: #fffaf0; border-radius: 16px; padding: 1rem 1.2rem; box-shadow: var(--shadow); }
.recipe h3 { font-size: 1rem; margin-top: 0.6rem; }
.tip { background: #ebfbee; padding: 0.5em 0.8em; border-radius: 10px; }
.rate { display: flex; gap: 0.5rem; align-items: center; justify-content: center; font-weight: 800; }
.rate .chosen { border-color: var(--mint); background: #e6fcf5; }
.side-board { position: sticky; top: 80px; }
@media (max-width: 1100px) { .wrap { grid-template-columns: 1fr; } .order-layout { grid-template-columns: 1fr; } .kitchen-line { grid-template-columns: repeat(2, 1fr); } .served { grid-template-columns: 1fr; } }
</style>
