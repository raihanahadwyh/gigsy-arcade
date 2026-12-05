<template>
  <div class="picker" ref="root">
    <button class="trigger" :aria-expanded="open" aria-haspopup="listbox" :title="'Your AI helper\'s brain: ' + (brain.active.value?.name || '')"
      @click="toggle">
      <span class="label">🧠 AI brain</span>
      <span class="value">{{ brain.active.value?.emoji }} {{ brain.active.value?.name || 'Loading…' }}</span>
      <span aria-hidden="true">▾</span>
    </button>
    <div v-if="open" class="panel pop-in" role="listbox" aria-label="Choose your AI brain">
      <p class="intro">Pick the brain your AI characters use. Each brain thinks a little differently, so the same game can feel new!
        <button class="link" @click="explain = !explain">What's an AI brain?</button></p>
      <p v-if="explain" class="explain">
        An <strong>AI model</strong> is like a brain for the computer characters. Different teams build different brains:
        some are super fast, some think very carefully, and some live right on your computer. The game rules stay the same,
        only the way the characters talk changes. Try the same case with two brains and spot the difference!
      </p>
      <button v-for="b in brain.brains.value" :key="b.id" class="option" role="option" :aria-selected="b.id === brain.current.value"
        :class="{ on: b.id === brain.current.value, off: !b.ready }" :disabled="!b.ready || busy" @click="pick(b)">
        <span class="emoji">{{ b.emoji }}</span>
        <span class="text">
          <strong>{{ b.name }}</strong>
          <small>{{ b.about }}</small>
          <span class="traits">
            <span v-if="b.traits?.speed" title="Speed">Speed {{ '⚡'.repeat(b.traits.speed) }}</span>
            <span v-if="b.traits?.smarts" title="Thinking">Thinking {{ '🧠'.repeat(b.traits.smarts) }}</span>
            <span v-if="b.traits?.where">Lives: {{ b.traits.where }}</span>
          </span>
          <em v-if="!b.ready" class="not-ready">Not set up yet. Ask a grown-up!</em>
        </span>
        <span v-if="b.id === brain.current.value" class="tick" aria-hidden="true">✔</span>
      </button>
      <p v-if="brain.practiceOnly.value" class="hint">This Gigsy is in practice mode, so only Practice Pal is awake.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
const brain = useBrain()
const sound = useSound()
const toast = useToast()
const open = ref(false)
const explain = ref(false)
const busy = ref(false)
const root = ref<HTMLElement | null>(null)

function toggle() { open.value = !open.value; sound.play('ui.open'); if (open.value) brain.load() }
async function pick(b: Brain) {
  if (b.id === brain.current.value) { open.value = false; return }
  busy.value = true
  try {
    await brain.choose(b.id)
    sound.play('reward.unlock', { caption: `${b.emoji} New brain!` })
    toast.show(`Your AI helpers now think with ${b.emoji} ${b.name}!`, 'ok')
    open.value = false
  } catch (e) { toast.fail(e) }
  busy.value = false
}
function outside(e: MouseEvent) { if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false }
onMounted(() => { brain.load(); document.addEventListener('click', outside) })
onBeforeUnmount(() => document.removeEventListener('click', outside))
</script>

<style scoped>
.picker { position: relative; }
.trigger { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.1; border: 2px solid #e5dbff; background: #f3f0ff; color: var(--ink); border-radius: 12px; padding: 0.25em 0.8em; min-height: 44px; }
.trigger > span[aria-hidden] { position: absolute; right: 0.5em; top: 50%; transform: translateY(-50%); font-size: 0.7rem; }
.trigger { padding-right: 1.6em; position: relative; }
.label { font-size: 0.7rem; font-weight: 800; color: #7048e8; }
.value { font-weight: 800; }
.panel { position: absolute; right: 0; top: calc(100% + 8px); z-index: 30; width: min(420px, 92vw); background: #fff; border-radius: 18px; box-shadow: var(--shadow); padding: 0.9rem; max-height: 75vh; overflow-y: auto; }
.intro { margin: 0 0 0.6rem; font-size: 0.9rem; }
.link { background: none; border: none; color: var(--sky); font-weight: 800; padding: 0; text-decoration: underline; }
.explain { background: #f3f0ff; border-radius: 12px; padding: 0.6rem 0.8rem; font-size: 0.88rem; }
.option { display: flex; gap: 0.7rem; align-items: flex-start; width: 100%; text-align: left; border: 2px solid var(--line); background: #fff; border-radius: 14px; padding: 0.6rem; margin-bottom: 0.5rem; color: var(--ink); }
.option.on { border-color: #7048e8; background: #f8f5ff; }
.option.off { opacity: 0.55; }
.option:not(:disabled):hover { border-color: #b197fc; }
.emoji { font-size: 2rem; line-height: 1; }
.text { display: flex; flex-direction: column; gap: 0.15rem; flex: 1; }
.text small { color: var(--ink-soft); }
.traits { display: flex; flex-wrap: wrap; gap: 0.6rem; font-size: 0.75rem; font-weight: 700; color: #5f3dc4; }
.not-ready { font-size: 0.78rem; color: #c0392b; font-style: normal; font-weight: 700; }
.tick { color: #7048e8; font-weight: 800; }
</style>
