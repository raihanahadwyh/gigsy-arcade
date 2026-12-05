<template>
  <div class="page narrow">
    <section class="card">
      <h1>Choose a new password</h1>
      <p v-if="!token" class="error-text">This reset link is missing its code. Ask for a new link from the sign-in page.</p>
      <form v-else @submit.prevent="submit">
        <div class="field"><label for="np">New password (10+ characters)</label><input id="np" v-model="password" type="password" autocomplete="new-password" required></div>
        <div class="field"><label for="na">Type it again</label><input id="na" v-model="again" type="password" autocomplete="new-password" required></div>
        <p v-if="error" class="error-text" role="alert">{{ error }}</p>
        <p v-if="done" class="ok-text" role="status">{{ done }}</p>
        <button class="btn" :disabled="busy || !!done">Save new password</button>
      </form>
      <NuxtLink to="/login" class="back-link">← Back to sign in</NuxtLink>
    </section>
  </div>
</template>

<script setup lang="ts">
const token = ref('')
const password = ref('')
const again = ref('')
const error = ref('')
const done = ref('')
const busy = ref(false)
onMounted(() => {
  const params = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  token.value = params.get('token') || ''
  history.replaceState(null, '', '/reset')
})
async function submit() {
  busy.value = true
  error.value = ''
  try {
    done.value = (await api('/api/auth/reset', { body: { token: token.value, password: password.value, password_again: again.value } })).message
  } catch (e) { error.value = friendlyError(e) }
  busy.value = false
}
</script>

<style scoped>
.narrow { max-width: 520px; padding-top: 3rem; }
.back-link { display: inline-block; margin-top: 1rem; }
</style>
