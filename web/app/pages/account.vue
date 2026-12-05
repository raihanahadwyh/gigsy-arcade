<template>
  <div class="page narrow">
    <h1>⚙️ Account</h1>
    <section class="card">
      <h2>City Pass</h2>
      <p>Username: <strong>{{ auth.user.value?.username }}</strong> · Game ID: <code>{{ auth.user.value?.game_id }}</code></p>
    </section>

    <section class="card">
      <h2>🔊 Sound</h2>
      <label class="row"><input type="checkbox" :checked="!sound.settings.value.muted" @change="sound.toggleMute()"> Sound on</label>
      <label class="row"><input type="checkbox" :checked="sound.settings.value.musicOn" @change="sound.setMusicOn(($event.target as HTMLInputElement).checked)"> Background music</label>
      <label class="row">Master <input v-model.number="sound.settings.value.master" type="range" min="0" max="1" step="0.05" @change="sound.save()"></label>
      <label class="row">Music <input v-model.number="sound.settings.value.music" type="range" min="0" max="1" step="0.05" @change="sound.save()"></label>
      <label class="row">Effects <input v-model.number="sound.settings.value.sfx" type="range" min="0" max="1" step="0.05" @change="sound.save(); sound.play('reward.sparks_s')"></label>
    </section>

    <section class="card">
      <h2>Change username</h2>
      <form @submit.prevent="changeName">
        <div class="field"><label for="nu">New username</label><input id="nu" v-model="newName" maxlength="20" required></div>
        <div class="field"><label for="cp1">Current password</label><input id="cp1" v-model="current1" type="password" autocomplete="current-password" required></div>
        <button class="btn small">Save username</button>
      </form>
    </section>

    <section class="card">
      <h2>Change password</h2>
      <form @submit.prevent="changePassword">
        <div class="field"><label for="cp2">Current password</label><input id="cp2" v-model="current2" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="np">New password (10+ characters)</label><input id="np" v-model="newPassword" type="password" autocomplete="new-password" required></div>
        <div class="field"><label for="na">Type it again</label><input id="na" v-model="newAgain" type="password" autocomplete="new-password" required></div>
        <button class="btn small">Change password</button>
      </form>
    </section>

    <section class="card">
      <h2>Sign out everywhere</h2>
      <p>Signs this account out on every device.</p>
      <button class="btn small secondary" @click="auth.logout(true)">Sign out everywhere</button>
    </section>

    <section class="card danger">
      <h2>Delete account</h2>
      <p>This removes the account and every result from all leaderboards. It can't be undone.</p>
      <form @submit.prevent="remove">
        <div class="field"><label for="dp">Password</label><input id="dp" v-model="deletePassword" type="password" autocomplete="current-password" required></div>
        <button class="btn small coral">Delete my account</button>
      </form>
    </section>
  </div>
</template>

<script setup lang="ts">
const auth = useAuth()
const sound = useSound()
const toast = useToast()
const newName = ref('')
const current1 = ref('')
const current2 = ref('')
const newPassword = ref('')
const newAgain = ref('')
const deletePassword = ref('')

async function changeName() {
  try {
    const res = await api('/api/me/username', { body: { current_password: current1.value, username: newName.value } })
    auth.user.value = { ...auth.user.value!, ...res.user }
    toast.show('Username saved!', 'ok')
    current1.value = ''
  } catch (e) { toast.fail(e) }
}
async function changePassword() {
  try {
    await api('/api/me/password', { body: { current_password: current2.value, new_password: newPassword.value, password_again: newAgain.value } })
    toast.show('Password changed. Please sign in again.', 'ok')
    auth.user.value = null
    await navigateTo('/login')
  } catch (e) { toast.fail(e) }
}
async function remove() {
  if (!confirmDelete()) return
  try {
    await api('/api/me', { method: 'DELETE', body: { password: deletePassword.value } })
    auth.user.value = null
    await navigateTo('/login')
  } catch (e) { toast.fail(e) }
}
function confirmDelete() { return deletePassword.value.length > 0 }
</script>

<style scoped>
.narrow { max-width: 720px; }
.card { margin-bottom: 1rem; }
.row { display: flex; gap: 0.6rem; align-items: center; margin: 0.4rem 0; font-weight: 700; }
.danger { border: 2px solid #f3c1bb; }
</style>
