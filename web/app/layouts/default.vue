<template>
  <div class="shell" :class="{ 'reduced-motion': reduced }">
    <header v-if="auth.user.value" class="top">
      <NuxtLink to="/" class="logo" aria-label="Gigsy City map" @click="sound.play('ui.tap')">
        <span class="logo-word">g<span class="spark-i">i<span class="spark">⚡</span></span>gsy</span>
      </NuxtLink>
      <nav class="nav">
        <NuxtLink to="/" class="nav-link">🗺️ City</NuxtLink>
        <NuxtLink to="/passport" class="nav-link">🛂 Passport</NuxtLink>
        <NuxtLink to="/parents" class="nav-link">👪 Parents</NuxtLink>
      </nav>
      <div class="right">
        <NuxtLink to="/account" class="pass" title="Your City Pass">
          <span class="pass-name">{{ auth.user.value.username }}</span>
          <span class="pass-id">{{ auth.user.value.game_id }}</span>
        </NuxtLink>
        <BrainPicker />
        <span class="sparks" title="Sparks earned">⚡ {{ sparks }}</span>
        <button class="icon-btn" :aria-label="sound.settings.value.muted ? 'Turn sound on' : 'Mute sound'" @click="sound.toggleMute()">
          {{ sound.settings.value.muted ? '🔇' : '🔊' }}
        </button>
        <button class="btn small secondary" @click="auth.logout()">Sign out</button>
      </div>
    </header>
    <main>
      <slot />
    </main>
    <div class="toasts" role="status" aria-live="polite">
      <div v-for="t in toast.toasts.value" :key="t.id" class="toast" :class="t.tone">{{ t.text }}</div>
    </div>
    <div v-if="sound.caption.value" class="caption" aria-live="polite">{{ sound.caption.value }}</div>
  </div>
</template>

<script setup lang="ts">
const auth = useAuth()
const sound = useSound()
const toast = useToast()
const sparks = useState<number>('sparks', () => 0)
const reduced = computed(() => false)

async function loadSparks() {
  if (!auth.user.value) return
  try { sparks.value = (await api('/api/me/passport')).sparks } catch { /* shown elsewhere */ }
}
watch(() => auth.user.value, loadSparks, { immediate: true })
onMounted(() => {
  Howler_unlock()
})
function Howler_unlock() {
  const once = () => { sound.play('ui.tap'); window.removeEventListener('pointerdown', once) }
  window.addEventListener('pointerdown', once, { once: true })
}
</script>

<style scoped>
.top {
  position: sticky; top: 0; z-index: 20; display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
  padding: 0.55rem 1.2rem; background: rgba(255, 255, 255, 0.92); backdrop-filter: blur(6px);
  border-bottom: 3px solid var(--sun);
}
.logo { text-decoration: none; color: var(--sky); font-family: var(--font-display); font-weight: 700; font-size: 1.9rem; }
.spark-i { position: relative; }
.spark { position: absolute; top: -0.55em; left: -0.05em; font-size: 0.55em; }
.nav { display: flex; gap: 0.4rem; }
.nav-link { text-decoration: none; color: var(--ink); font-weight: 800; padding: 0.35em 0.8em; border-radius: 999px; }
.nav-link.router-link-exact-active { background: var(--sky-light); color: var(--sky); }
.right { margin-left: auto; display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
.pass { display: flex; flex-direction: column; line-height: 1.05; text-decoration: none; color: var(--ink); background: var(--sky-light); padding: 0.3em 0.8em; border-radius: 12px; }
.pass-name { font-weight: 800; }
.pass-id { font-size: 0.75rem; font-family: 'JetBrains Mono', monospace; color: var(--ink-soft); }
.sparks { font-weight: 800; background: #fff4cc; padding: 0.3em 0.75em; border-radius: 999px; }
.icon-btn { width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--line); background: #fff; font-size: 1.2rem; }
.toasts { position: fixed; bottom: 1rem; left: 50%; transform: translateX(-50%); z-index: 60; display: flex; flex-direction: column; gap: 0.5rem; width: min(92vw, 520px); }
.toast { padding: 0.8em 1.1em; border-radius: 14px; background: var(--ink); color: #fff; font-weight: 700; box-shadow: var(--shadow); animation: pop 0.3s ease-out; }
.toast.error { background: #c0392b; }
.toast.ok { background: #1e8e5a; }
.caption { position: fixed; top: 4.6rem; right: 1rem; z-index: 55; background: rgba(29, 36, 51, 0.88); color: #fff; padding: 0.4em 0.8em; border-radius: 10px; font-weight: 700; font-size: 0.9rem; }
</style>
