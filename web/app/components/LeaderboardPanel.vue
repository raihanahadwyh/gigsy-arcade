<template>
  <section class="board" :class="{ compact }" :aria-label="`${title} leaderboard`">
    <header>
      <h3>🏆 {{ title }}</h3>
      <button class="btn small secondary" :disabled="loading" @click="load">↻</button>
    </header>
    <p v-if="board?.rule && !compact" class="hint">{{ board.rule }}</p>
    <p v-if="error" class="error-text">{{ error }}</p>
    <ol v-if="board && board.top.length" class="rows">
      <li v-for="row in board.top" :key="row.game_id" :class="{ me: row.game_id === auth.user.value?.game_id }">
        <span class="rank">#{{ row.rank }}</span>
        <span class="who">{{ row.username }} <small>{{ row.game_id }}</small></span>
        <span class="score">{{ primary(row) }}</span>
      </li>
    </ol>
    <p v-else-if="board" class="hint">No results yet. Be the first!</p>
    <p v-if="board?.you && !inTop" class="you">You are <strong>#{{ board.you.rank }}</strong> · {{ primary(board.you) }}</p>
    <NuxtLink v-if="compact" :to="`/games/${game}/leaderboard`" class="more">See the full board →</NuxtLink>
  </section>
</template>

<script setup lang="ts">
const props = defineProps<{ game: 'mystery' | 'kitchen' | 'quiz'; compact?: boolean }>()
const auth = useAuth()
const board = ref<any>(null)
const loading = ref(false)
const error = ref('')
const TITLES = { mystery: 'Top Detectives', kitchen: 'Top Chefs', quiz: 'Top Producers' }
const title = computed(() => TITLES[props.game])
const inTop = computed(() => board.value?.top?.some((r: any) => r.game_id === board.value?.you?.game_id))

function primary(row: any) {
  if (props.game === 'mystery') return `${row.cases_solved} solved · ${row.questions_used} Qs`
  if (props.game === 'kitchen') return `${row.critic_total} ⭐ · ${row.redos} redos`
  return `${row.ratings_points} pts · ${row.episodes_finished} eps`
}

async function load() {
  loading.value = true
  error.value = ''
  try { board.value = await api(`/api/leaderboard/${props.game}`) } catch (e) { error.value = friendlyError(e) }
  loading.value = false
}
defineExpose({ load })
onMounted(load)
</script>

<style scoped>
.board { background: rgba(255, 255, 255, 0.94); border-radius: var(--radius); padding: 1rem; box-shadow: var(--shadow); color: var(--ink); }
header { display: flex; align-items: center; justify-content: space-between; }
h3 { margin: 0; font-size: 1.15rem; }
.rows { list-style: none; padding: 0; margin: 0.6rem 0 0; display: flex; flex-direction: column; gap: 0.3rem; }
li { display: grid; grid-template-columns: 2.6rem 1fr auto; gap: 0.5rem; align-items: center; padding: 0.35rem 0.55rem; border-radius: 10px; background: #f5f7fb; }
li.me { background: #fff4cc; font-weight: 800; }
.rank { font-weight: 800; color: var(--sky); }
.who small { color: var(--ink-soft); font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; }
.score { font-weight: 800; font-size: 0.9rem; }
.compact li:nth-child(n + 6) { display: none; }
.you { margin: 0.6rem 0 0; }
.more { display: inline-block; margin-top: 0.5rem; font-weight: 800; }
</style>
