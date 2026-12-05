<template>
  <div class="login">
    <section class="hero">
      <div class="logo-big">g<span class="spark-i">i<span class="spark">⚡</span></span>gsy</div>
      <p class="tag">Pick a gig. Find your thing.</p>
      <div class="pip">
        <div class="robot" aria-hidden="true">🤖</div>
        <p class="bubble">Welcome to Gigsy City! I'm Mayor Pip. Our Detective Agency, Fridge Wars Kitchen and TV Studio are short of workers today. Grab your City Pass and let's get to work!</p>
      </div>
    </section>

    <section class="card form-card">
      <div class="tabs" role="tablist">
        <button role="tab" :aria-selected="mode === 'login'" :class="{ on: mode === 'login' }" @click="mode = 'login'">Sign in</button>
        <button role="tab" :aria-selected="mode === 'register'" :class="{ on: mode === 'register' }" @click="mode = 'register'">Get your City Pass</button>
      </div>

      <form v-if="mode === 'login'" @submit.prevent="doLogin">
        <div class="field"><label for="le">Email</label><input id="le" v-model="email" type="email" autocomplete="email" required></div>
        <div class="field"><label for="lp">Password</label><input id="lp" v-model="password" type="password" autocomplete="current-password" required></div>
        <p v-if="error" class="error-text" role="alert">{{ error }}</p>
        <button class="btn" type="submit" :disabled="busy">Sign in</button>
        <button type="button" class="link" @click="mode = 'forgot'">Forgot your password?</button>
      </form>

      <form v-else-if="mode === 'register'" @submit.prevent="doRegister">
        <div class="field"><label for="re">Grown-up's email</label><input id="re" v-model="email" type="email" autocomplete="email" required>
          <span class="hint">A parent or guardian owns the account. We never show the email to other players.</span></div>
        <div class="field"><label for="ru">Username (shown on leaderboards)</label><input id="ru" v-model="username" autocomplete="username" maxlength="20" required>
          <span class="hint">3 to 20 letters, numbers or _. No real names, please!</span></div>
        <div class="rules">
          <strong>Password rules</strong>
          <ul>
            <li :class="{ ok: rules.length }">{{ rules.length ? '✅' : '⬜' }} 10 to 256 characters</li>
            <li :class="{ ok: rules.notSame }">{{ rules.notSame ? '✅' : '⬜' }} Not the same as your email or username</li>
            <li :class="{ ok: rules.notCommon }">{{ rules.notCommon ? '✅' : '⬜' }} Not a common password (try a short sentence!)</li>
            <li :class="{ ok: rules.match }">{{ rules.match ? '✅' : '⬜' }} Both boxes match</li>
          </ul>
        </div>
        <div class="field"><label for="rp">Password</label><input id="rp" v-model="password" type="password" autocomplete="new-password" required></div>
        <div class="field"><label for="ra">Type the password again</label><input id="ra" v-model="again" type="password" autocomplete="new-password" required></div>
        <p v-if="allOk" class="ok-text">✔ Meets the rules</p>
        <p v-if="error" class="error-text" role="alert">{{ error }}</p>
        <button class="btn sun" type="submit" :disabled="busy || !allOk">Create my City Pass</button>
      </form>

      <form v-else @submit.prevent="doForgot">
        <p v-if="resetOff" class="hint">Password reset is off on this computer, because no email was set up. Ask the grown-up who installed Gigsy.</p>
        <template v-else>
          <div class="field"><label for="fe">Email</label><input id="fe" v-model="email" type="email" autocomplete="email" required></div>
          <p v-if="info" class="ok-text" role="status">{{ info }}</p>
          <p v-if="error" class="error-text" role="alert">{{ error }}</p>
          <button class="btn" type="submit" :disabled="busy">Send me a reset link</button>
        </template>
        <button type="button" class="link" @click="mode = 'login'">Back to sign in</button>
      </form>
    </section>
  </div>
</template>

<script setup lang="ts">
definePageMeta({ layout: 'default' })
const COMMON = ['password123', '1234567890', 'qwertyuiop', 'password1234', 'iloveyou123', 'abcdefghij', 'qwerty12345', 'welcome123', '1111111111', 'aaaaaaaaaa', 'admin12345']
const auth = useAuth()
const sound = useSound()
const mode = ref<'login' | 'register' | 'forgot'>('login')
const email = ref('')
const username = ref('')
const password = ref('')
const again = ref('')
const error = ref('')
const info = ref('')
const busy = ref(false)
const resetOff = ref(false)

const rules = computed(() => ({
  length: password.value.length >= 10 && password.value.length <= 256,
  notSame: !!password.value && password.value.toLowerCase() !== email.value.trim().toLowerCase() && password.value.toLowerCase() !== username.value.trim().toLowerCase(),
  notCommon: !!password.value && !COMMON.includes(password.value.toLowerCase()),
  match: !!password.value && password.value === again.value,
}))
const allOk = computed(() => Object.values(rules.value).every(Boolean))

watch(mode, () => { error.value = ''; info.value = ''; sound.play('ui.tap') })
onMounted(async () => {
  try { resetOff.value = !(await api('/api/health')).reset_enabled } catch { /* assume on */ }
})

async function run(fn: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try { await fn() } catch (e) { error.value = friendlyError(e); sound.play('ui.oops') }
  busy.value = false
}
const doLogin = () => run(async () => { await auth.login(email.value, password.value); sound.play('ui.door'); await navigateTo('/') })
const doRegister = () => run(async () => { await auth.register(email.value, username.value, password.value, again.value); sound.play('reward.stamp'); await navigateTo('/') })
const doForgot = () => run(async () => { info.value = (await api('/api/auth/forgot', { body: { email: email.value } })).message })
</script>

<style scoped>
.login { display: grid; grid-template-columns: 1.1fr 1fr; gap: 2rem; max-width: 1100px; margin: 0 auto; padding: 3rem 1.2rem; align-items: start; }
.logo-big { font-family: var(--font-display); font-weight: 700; font-size: 5rem; color: var(--sky); line-height: 1; }
.spark-i { position: relative; }
.spark { position: absolute; top: -0.45em; left: 0; font-size: 0.5em; animation: bob 2s ease-in-out infinite; }
.tag { font-size: 1.4rem; font-weight: 800; margin-top: 0.3rem; }
.pip { display: flex; gap: 1rem; align-items: flex-start; margin-top: 2rem; }
.robot { font-size: 4rem; animation: bob 2.4s ease-in-out infinite; }
.bubble { background: #fff; border-radius: 18px; padding: 1rem 1.2rem; box-shadow: var(--shadow); font-weight: 700; position: relative; }
.form-card { padding: 1.6rem; }
.tabs { display: flex; gap: 0.4rem; margin-bottom: 1.2rem; background: #f1f4fa; padding: 0.3rem; border-radius: 999px; }
.tabs button { flex: 1; border: none; background: transparent; padding: 0.6em; border-radius: 999px; font-weight: 800; }
.tabs button.on { background: #fff; color: var(--sky); box-shadow: 0 2px 0 var(--line); }
.rules { background: #f7f9fd; border-radius: 12px; padding: 0.7rem 0.9rem; margin-bottom: 0.9rem; font-size: 0.92rem; }
.rules ul { list-style: none; padding: 0; margin: 0.3rem 0 0; }
.rules li.ok { color: #1e8e5a; font-weight: 700; }
.link { display: block; margin-top: 0.8rem; background: none; border: none; color: var(--sky); font-weight: 800; padding: 0; }
@media (max-width: 820px) { .login { grid-template-columns: 1fr; padding-top: 1.5rem; } .logo-big { font-size: 3.6rem; } }
</style>
