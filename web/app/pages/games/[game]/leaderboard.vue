<template>
  <div class="page narrow">
    <NuxtLink :to="`/games/${game}`" class="back-link">← Back to {{ job?.game }}</NuxtLink>
    <h1>{{ job?.emoji }} {{ job?.game }} leaderboard</h1>
    <LeaderboardPanel v-if="job" :game="game" />
    <NuxtLink to="/" class="back-link">← Back to Gigsy City</NuxtLink>
  </div>
</template>

<script setup lang="ts">
const route = useRoute()
const game = computed(() => String(route.params.game) as GameKey)
const job = computed(() => (GAME_KEYS.includes(game.value) ? JOBS[game.value] : null))
onMounted(() => { if (!job.value) navigateTo('/'); useSound().play('ui.board') })
</script>

<style scoped>
.narrow { max-width: 720px; display: flex; flex-direction: column; gap: 1rem; }
</style>
