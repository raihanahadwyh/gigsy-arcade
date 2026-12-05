<template>
  <div class="city">
    <div class="sky" aria-hidden="true">
      <span class="cloud c1">☁️</span><span class="cloud c2">☁️</span><span class="sun">🌞</span>
    </div>
    <div class="page">
      <div class="welcome">
        <span class="mayor" aria-hidden="true">🤖</span>
        <p class="bubble">
          Hi <strong>{{ auth.user.value?.username }}</strong>! {{ suggestion }}
          <span v-if="brain.active.value" class="brain-tip">Psst! Your AI helpers are thinking with
            <strong>{{ brain.active.value.emoji }} {{ brain.active.value.name }}</strong>. You can swap their brain with the 🧠 button at the top!</span>
        </p>
      </div>

      <h1 class="district-title">Starter District</h1>
      <div class="street">
        <article v-for="key in GAME_KEYS" :key="key" class="building" :class="key" @mouseenter="sound.play('ui.tap')">
          <div v-if="recommended === key" class="ribbon">Recommended next!</div>
          <div class="roof" :style="{ background: JOBS[key].color }"><span class="sign">{{ JOBS[key].building }}</span></div>
          <div class="facade">
            <div class="emoji" aria-hidden="true">{{ JOBS[key].emoji }}</div>
            <h2>{{ JOBS[key].game }}</h2>
            <p class="profession">Job: <strong>{{ JOBS[key].profession }}</strong>
              <span v-if="passport?.jobs?.[key]?.rank" class="rank">{{ passport.jobs[key].rank }}</span>
              <span v-if="passport?.jobs?.[key]?.stamp" class="stamped" title="Passport stamp earned">🛂</span>
            </p>
            <p class="rules">{{ JOBS[key].rules }}</p>
            <NuxtLink :to="`/games/${key}`" class="btn door" @click="sound.play('ui.door')">▶ Play</NuxtLink>
          </div>
        </article>
      </div>

      <h2 class="district-title next">Next District <small>across the bridge</small></h2>
      <div class="next-street">
        <article v-for="p in NEXT_DISTRICT" :key="p.id" class="locked">
          <div class="scaffold" aria-hidden="true">{{ p.emoji }}</div>
          <h3>{{ p.building }}</h3>
          <p>{{ p.name }} · <span v-if="unlocked(p.id)" class="ok-text">Unlocked · opening soon</span>
            <span v-else>🔒 Passport {{ passport?.stamps ?? 0 }}/3</span></p>
          <NuxtLink v-if="!unlocked(p.id)" :to="passport?.complete ? '/passport' : '/parents'" class="btn small secondary">
            {{ passport?.complete ? 'Unlock with your Passport' : 'Ask a parent to unlock' }}
          </NuxtLink>
        </article>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const auth = useAuth()
const sound = useSound()
const brain = useBrain()
const passport = ref<any>(null)

const recommended = computed(() => {
  if (!passport.value) return null
  return GAME_KEYS.find((k) => !passport.value.jobs[k].stamp) || null
})
const suggestion = computed(() => {
  if (!passport.value) return 'Pick any building to start your first shift.'
  if (passport.value.complete) return 'Your Career Passport is complete! Visit your Passport to unlock a new profession.'
  if (passport.value.stamps === 0) return 'Every building is open. Pick any job to start your first shift!'
  const next = recommended.value ? JOBS[recommended.value] : null
  return next ? `Nice work! The ${next.building} needs a ${next.profession} next.` : 'Pick a building!'
})
function unlocked(id: string) { return passport.value?.unlocked?.includes(id) }

onMounted(async () => {
  sound.music('music.city')
  try { passport.value = await api('/api/me/passport') } catch (e) { useToast().fail(e) }
})
</script>

<style scoped>
.city { position: relative; overflow: hidden; }
.sky { position: absolute; inset: 0 0 auto; height: 220px; pointer-events: none; }
.cloud { position: absolute; font-size: 3rem; opacity: 0.85; animation: drift 40s linear infinite; }
.c1 { top: 30px; left: -10%; } .c2 { top: 90px; left: -30%; animation-duration: 55s; }
.sun { position: absolute; right: 6%; top: 18px; font-size: 3rem; }
@keyframes drift { to { transform: translateX(130vw); } }
.welcome { display: flex; gap: 0.8rem; align-items: center; margin: 1rem 0 1.6rem; position: relative; }
.mayor { font-size: 3rem; animation: bob 2.4s ease-in-out infinite; }
.brain-tip { display: block; margin-top: 0.3rem; font-weight: 600; color: #5f3dc4; }
.bubble { background: #fff; border-radius: 18px; padding: 0.8rem 1.1rem; box-shadow: var(--shadow); font-weight: 700; margin: 0; }
.district-title { font-size: 1.6rem; }
.district-title small { font-size: 0.9rem; color: var(--ink-soft); font-weight: 600; }
.street { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.4rem; padding-bottom: 1.6rem; border-bottom: 14px solid #9aa3b5; border-radius: 0 0 6px 6px; position: relative; }
.building { position: relative; display: flex; flex-direction: column; transition: transform 0.2s ease; }
.building:hover { transform: translateY(-6px) rotate(-0.4deg); }
.roof { border-radius: 18px 18px 0 0; padding: 0.9rem; text-align: center; clip-path: polygon(0 30%, 50% 0, 100% 30%, 100% 100%, 0 100%); padding-top: 2.2rem; }
.sign { background: #fff; color: var(--ink); font-family: var(--font-display); font-weight: 700; padding: 0.2em 0.7em; border-radius: 8px; font-size: 0.95rem; }
.facade { flex: 1; background: #fff; border-radius: 0 0 18px 18px; padding: 1rem 1.1rem 1.2rem; box-shadow: var(--shadow); display: flex; flex-direction: column; }
.emoji { font-size: 3.2rem; text-align: center; animation: bob 3s ease-in-out infinite; }
.mystery .facade { background: linear-gradient(180deg, #f3f0ff, #fff); }
.kitchen .facade { background: linear-gradient(180deg, #fff2e6, #fff); }
.quiz .facade { background: linear-gradient(180deg, #ffe9f1, #fff); }
.profession { margin: 0.2rem 0; }
.rank { background: var(--sky-light); color: var(--sky); padding: 0.1em 0.6em; border-radius: 999px; font-size: 0.8rem; font-weight: 800; margin-left: 0.3rem; }
.stamped { margin-left: 0.3rem; }
.rules { flex: 1; color: var(--ink-soft); }
.door { align-self: stretch; font-size: 1.15rem; }
.ribbon { position: absolute; top: 10px; right: -6px; z-index: 2; background: var(--coral); color: #fff; font-weight: 800; padding: 0.25em 0.8em; border-radius: 6px; transform: rotate(6deg); box-shadow: var(--shadow); }
.next { margin-top: 2rem; }
.next-street { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; }
.locked { background: repeating-linear-gradient(45deg, #f4f4f6, #f4f4f6 12px, #eceef3 12px, #eceef3 24px); border-radius: var(--radius); padding: 1rem; text-align: center; border: 3px dashed #c5cad6; }
.scaffold { font-size: 2.4rem; filter: grayscale(0.7); }
.locked h3 { margin: 0.3rem 0; }
@media (max-width: 900px) { .street, .next-street { grid-template-columns: 1fr; } }
</style>
