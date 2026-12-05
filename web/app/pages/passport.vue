<template>
  <div class="page">
    <h1>🛂 Career Passport</h1>
    <p class="hint">Earn a stamp in each job of the Starter District to complete your Passport and unlock a new profession for free.</p>
    <div v-if="data" class="book">
      <article v-for="key in GAME_KEYS" :key="key" class="page-card" :class="{ stamped: data.jobs[key].stamp }">
        <div class="stamp-slot">
          <span v-if="data.jobs[key].stamp" class="stamp-mark pop-in" :style="{ borderColor: JOBS[key].color, color: JOBS[key].color }">{{ JOBS[key].emoji }}<br>{{ JOBS[key].profession.toUpperCase() }}</span>
          <span v-else class="empty">No stamp yet</span>
        </div>
        <h2>{{ JOBS[key].profession }}</h2>
        <p>Rank: <strong>{{ data.jobs[key].rank || '—' }}</strong></p>
        <p>Shifts: {{ data.jobs[key].shifts }} · Successful: {{ data.jobs[key].successes }}</p>
        <p>⚡ {{ data.jobs[key].sparks }} Sparks</p>
        <NuxtLink :to="`/games/${key}`" class="btn small">Work a shift</NuxtLink>
      </article>
    </div>

    <section v-if="data" class="card unlock">
      <h2>{{ data.complete ? '🎉 Passport complete!' : `Stamps: ${data.stamps}/3` }}</h2>
      <p v-if="data.complete && data.free_unlocks > 0">Choose one new profession to unlock for free:</p>
      <p v-else-if="data.complete">You've used your free unlock. A grown-up can unlock more in the Parents area.</p>
      <p v-else>Complete all three jobs to unlock your first new profession, or ask a grown-up to unlock one.</p>
      <div class="choices">
        <div v-for="p in NEXT_DISTRICT" :key="p.id" class="choice">
          <span class="big">{{ p.emoji }}</span>
          <strong>{{ p.name }}</strong>
          <span v-if="data.unlocked.includes(p.id)" class="ok-text">Unlocked · opening soon</span>
          <button v-else class="btn small sun" :disabled="!data.complete || data.free_unlocks < 1 || busy" @click="unlock(p.id)">Unlock</button>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
const data = ref<any>(null)
const busy = ref(false)
const sound = useSound()
const toast = useToast()
async function load() { try { data.value = await api('/api/me/passport') } catch (e) { toast.fail(e) } }
async function unlock(id: string) {
  busy.value = true
  try {
    const res = await api('/api/me/unlocks', { body: { profession: id } })
    sound.play('reward.unlock', { caption: '🔓 Unlocked!' })
    toast.show(res.message, 'ok')
    await load()
  } catch (e) { toast.fail(e) }
  busy.value = false
}
onMounted(() => { load(); sound.music('music.city') })
</script>

<style scoped>
.book { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; background: #7b4f2c; padding: 1rem; border-radius: 20px; box-shadow: var(--shadow); }
.page-card { background: #fffaf0; border-radius: 14px; padding: 1rem; text-align: center; }
.stamp-slot { height: 120px; display: grid; place-items: center; }
.stamp-mark { border: 4px double; border-radius: 50%; width: 110px; height: 110px; display: grid; place-items: center; font-family: var(--font-display); font-weight: 700; transform: rotate(-12deg); font-size: 0.9rem; line-height: 1.1; }
.empty { color: #b7b0a2; border: 3px dashed #d8cfbd; border-radius: 50%; width: 100px; height: 100px; display: grid; place-items: center; font-size: 0.85rem; }
.unlock { margin-top: 1.4rem; }
.choices { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.8rem; }
.choice { display: flex; flex-direction: column; align-items: center; gap: 0.4rem; padding: 0.8rem; background: #f7f9fd; border-radius: 14px; }
.big { font-size: 2.2rem; }
@media (max-width: 800px) { .book, .choices { grid-template-columns: 1fr; } }
</style>
