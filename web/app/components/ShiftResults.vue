<template>
  <div class="overlay" role="dialog" aria-modal="true" :aria-label="`${job.profession} shift results`">
    <div class="panel pop-in">
      <div class="badge" :style="{ background: job.color }">{{ job.emoji }}</div>
      <h2>{{ title }}</h2>
      <p class="message">{{ message }}</p>

      <div class="wage">
        <span>Shift wage</span>
        <strong>⚡ {{ shown }}</strong>
      </div>
      <p v-if="stampNew" class="stamp pop-in">🛂 New Passport stamp: <strong>{{ job.profession }}</strong>!</p>
      <p v-if="rankUp" class="rank pop-in">🎖️ Rank up! You're now a <strong>{{ rankUp }} {{ job.profession }}</strong>.</p>
      <p v-if="passportDone" class="complete pop-in">
        🎉 Career Passport complete! Pick a new profession to unlock in your
        <NuxtLink to="/passport">Passport</NuxtLink>.
      </p>

      <article class="jobcard">
        <h3>Real Job Card: {{ job.profession }}</h3>
        <p>{{ job.card.does }}</p>
        <p><strong>School subjects:</strong> {{ job.card.subjects.join(' · ') }}</p>
        <p><strong>Skills you used today:</strong> {{ job.card.skills.join(', ') }}</p>
        <p class="fact">💡 {{ job.card.fact }}</p>
      </article>

      <div class="actions">
        <button class="btn" @click="$emit('again')">Play again</button>
        <NuxtLink :to="`/games/${game}/leaderboard`" class="btn secondary">🏆 Leaderboard</NuxtLink>
        <NuxtLink to="/" class="btn secondary">Back to Gigsy City</NuxtLink>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ game: GameKey; title: string; message: string; before: any }>()
defineEmits(['again'])
const job = computed(() => JOBS[props.game])
const sound = useSound()
const sparks = useState<number>('sparks', () => 0)
const shown = ref(0)
const stampNew = ref(false)
const rankUp = ref('')
const passportDone = ref(false)

onMounted(async () => {
  let after: any = null
  try { after = await api('/api/me/passport') } catch { return }
  const gained = Math.max(0, (after.jobs[props.game]?.sparks || 0) - (props.before?.jobs?.[props.game]?.sparks || 0))
  sparks.value = after.sparks
  sound.play(gained >= 100 ? 'reward.sparks_l' : gained >= 40 ? 'reward.sparks_m' : 'reward.sparks_s', { caption: `⚡ +${gained} Sparks` })
  const start = performance.now()
  const step = (now: number) => {
    const t = Math.min(1, (now - start) / 900)
    shown.value = Math.round(gained * (1 - Math.pow(1 - t, 3)))
    if (t < 1) requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
  const wasStamp = props.before?.jobs?.[props.game]?.stamp
  setTimeout(() => {
    if (!wasStamp && after.jobs[props.game]?.stamp) { stampNew.value = true; sound.play('reward.stamp', { caption: '🛂 Stamp!' }) }
    const oldRank = props.before?.jobs?.[props.game]?.rank
    const newRank = after.jobs[props.game]?.rank
    if (newRank && newRank !== oldRank && oldRank) { rankUp.value = newRank; setTimeout(() => sound.play('reward.rank_up'), 500) }
    if (after.complete && !props.before?.complete) { passportDone.value = true; setTimeout(() => sound.play('reward.passport_complete', { caption: '🎉 Passport complete!' }), 900) }
  }, 1000)
})
</script>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 50; background: rgba(15, 20, 35, 0.6); display: grid; place-items: center; padding: 1rem; overflow-y: auto; }
.panel { background: var(--paper); color: var(--ink); width: min(620px, 100%); border-radius: 24px; padding: 1.6rem; box-shadow: var(--shadow); text-align: center; position: relative; }
.badge { width: 76px; height: 76px; border-radius: 50%; display: grid; place-items: center; font-size: 2.4rem; margin: -3.2rem auto 0.6rem; border: 5px solid #fff; }
.message { font-size: 1.05rem; }
.wage { display: inline-flex; gap: 0.8rem; align-items: center; background: #fff4cc; padding: 0.5em 1.2em; border-radius: 999px; font-size: 1.2rem; }
.wage strong { font-family: var(--font-display); font-size: 1.6rem; }
.stamp, .rank, .complete { font-weight: 700; }
.jobcard { text-align: left; background: #fff; border: 2px dashed var(--line); border-radius: 16px; padding: 0.9rem 1.1rem; margin: 1rem 0; }
.jobcard h3 { font-size: 1.1rem; }
.fact { background: var(--sky-light); padding: 0.5em 0.8em; border-radius: 10px; }
.actions { display: flex; gap: 0.6rem; justify-content: center; flex-wrap: wrap; }
</style>
