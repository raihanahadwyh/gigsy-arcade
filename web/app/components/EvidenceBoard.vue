<template>
  <div class="overlay" role="dialog" aria-modal="true" aria-label="Evidence board">
    <div class="cork" ref="cork" @pointermove="move" @pointerup="drop" @pointerleave="drop">
      <header>
        <h2>📌 Evidence board</h2>
        <p>Drag cards around. Click two cards to tie them with red string. This board is just for you: it never changes the verdict.</p>
        <div class="tools">
          <button class="btn small secondary" @click="links = []; save()">Remove strings</button>
          <button class="btn small" @click="$emit('close')">Close</button>
        </div>
      </header>
      <svg class="strings" aria-hidden="true">
        <line v-for="(l, i) in drawn" :key="i" :x1="l.x1" :y1="l.y1" :x2="l.x2" :y2="l.y2" />
      </svg>
      <div v-for="item in items" :key="item.id" class="pin" :class="[item.kind, { selected: selected === item.id }]"
        :style="{ left: pos[item.id].x + 'px', top: pos[item.id].y + 'px' }" @pointerdown="grab($event, item.id)" @click="link(item.id)">
        <span class="tack" aria-hidden="true">📍</span>
        <span v-if="item.kind === 'suspect'" class="face">{{ item.face }}</span>
        <span class="label">{{ item.label }}</span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
const props = defineProps<{ game: any; faces: Record<string, string> }>()
defineEmits(['close'])
const sound = useSound()
const key = `gigsy.board.${props.game.id}`
const items = computed(() => [
  ...props.game.case.suspects.map((s: any) => ({ id: s.id, kind: 'suspect', label: s.name, face: props.faces[s.id] })),
  ...props.game.clues.map((c: any) => ({ id: c.id, kind: 'clue', label: c.text, face: '' })),
])
const pos = reactive<Record<string, { x: number; y: number }>>({})
const links = ref<[string, string][]>([])
const selected = ref('')
let dragging: { id: string; dx: number; dy: number; moved: boolean } | null = null

function load() {
  let saved: any = {}
  try { saved = JSON.parse(localStorage.getItem(key) || '{}') } catch { saved = {} }
  items.value.forEach((item: any, i: number) => {
    pos[item.id] = saved.pos?.[item.id] || (item.kind === 'suspect' ? { x: 30 + i * 150, y: 120 } : { x: 40 + ((i - 5) % 4) * 210, y: 270 + Math.floor((i - 5) / 4) * 150 })
  })
  links.value = saved.links || []
}
function save() { try { localStorage.setItem(key, JSON.stringify({ pos, links: links.value })) } catch { /* ignore */ } }

function grab(e: PointerEvent, id: string) { dragging = { id, dx: e.clientX - pos[id].x, dy: e.clientY - pos[id].y, moved: false } }
function move(e: PointerEvent) {
  if (!dragging) return
  dragging.moved = true
  pos[dragging.id] = { x: Math.max(0, e.clientX - dragging.dx), y: Math.max(90, e.clientY - dragging.dy) }
}
function drop() { if (dragging?.moved) save(); setTimeout(() => (dragging = null), 0) }
function link(id: string) {
  if (dragging?.moved) return
  if (!selected.value) { selected.value = id; sound.play('ui.tap'); return }
  if (selected.value !== id) { links.value.push([selected.value, id]); sound.play('mystery.clue'); save() }
  selected.value = ''
}
const drawn = computed(() => links.value.filter(([a, b]) => pos[a] && pos[b]).map(([a, b]) => ({ x1: pos[a].x + 60, y1: pos[a].y + 12, x2: pos[b].x + 60, y2: pos[b].y + 12 })))
onMounted(load)
</script>

<style scoped>
.overlay { position: fixed; inset: 0; z-index: 42; background: rgba(0, 0, 0, 0.7); padding: 1rem; }
.cork { position: relative; width: 100%; height: 100%; border-radius: 16px; overflow: auto; background: #b98a57 radial-gradient(#a87947 1px, transparent 1px) 0 0 / 12px 12px; box-shadow: inset 0 0 40px rgba(0, 0, 0, 0.4); touch-action: none; }
header { position: sticky; top: 0; left: 0; padding: 0.8rem 1rem; background: rgba(60, 40, 20, 0.85); color: #fff; display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; z-index: 3; }
header h2 { margin: 0; font-family: 'Playfair Display', serif; }
header p { margin: 0; flex: 1; font-size: 0.9rem; }
.tools { display: flex; gap: 0.5rem; }
.strings { position: absolute; inset: 0; width: 2000px; height: 1400px; pointer-events: none; z-index: 1; }
.strings line { stroke: #d63031; stroke-width: 3; }
.pin { position: absolute; z-index: 2; width: 190px; background: #f4ecd8; color: #2b2418; padding: 0.6rem 0.6rem 0.5rem; border-radius: 4px; font-family: 'Special Elite', monospace; font-size: 0.78rem; box-shadow: 0 6px 14px rgba(0, 0, 0, 0.4); cursor: grab; user-select: none; }
.pin.suspect { width: 120px; background: #fff; text-align: center; font-family: var(--font-body); font-weight: 800; }
.pin.selected { outline: 3px solid #d63031; }
.tack { position: absolute; top: -12px; left: 50%; transform: translateX(-50%); }
.face { display: block; font-size: 2rem; }
</style>
