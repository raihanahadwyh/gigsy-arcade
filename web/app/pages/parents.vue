<template>
  <div class="page narrow">
    <h1>👪 For parents and guardians</h1>
    <section v-if="!unlockedGate" class="card">
      <h2>Parent check</h2>
      <p>Please type the account password, then solve the check below. Children: ask a grown-up to help!</p>
      <form @submit.prevent="openGate">
        <div class="field"><label for="pp">Account password</label><input id="pp" v-model="password" type="password" autocomplete="current-password" required></div>
        <div class="field"><label for="pc">Type this number in digits: <strong>{{ words }}</strong></label><input id="pc" v-model="answer" inputmode="numeric" required></div>
        <p v-if="error" class="error-text">{{ error }}</p>
        <button class="btn">Continue</button>
      </form>
    </section>

    <template v-else>
      <section class="card">
        <h2>Progress report</h2>
        <ul v-if="passport">
          <li v-for="key in GAME_KEYS" :key="key">{{ JOBS[key].profession }}: {{ passport.jobs[key].shifts }} shifts, rank {{ passport.jobs[key].rank || '—' }}.
            Skills practised: {{ JOBS[key].card.skills.join(', ') }}.</li>
        </ul>
      </section>
      <section class="card">
        <h2>Unlock a profession now</h2>
        <p>Your child can unlock a new profession for free by completing the Career Passport. You can also unlock one straight away.</p>
        <div class="choices">
          <button v-for="p in NEXT_DISTRICT" :key="p.id" class="btn secondary" :disabled="busy" @click="buy(p.id)">{{ p.emoji }} {{ p.name }}</button>
        </div>
        <p v-if="message" class="ok-text">{{ message }}</p>
        <p class="hint">Payments are not switched on in this version. Nothing will be charged.</p>
      </section>
    </template>
  </div>
</template>

<script setup lang="ts">
const NUMBERS = ['twelve', 'twenty-seven', 'thirty-four', 'forty-one', 'fifty-eight', 'sixty-three', 'seventy-five', 'eighty-six']
const VALUES = [12, 27, 34, 41, 58, 63, 75, 86]
const pick = Math.floor(Math.random() * NUMBERS.length)
const words = NUMBERS[pick]
const password = ref('')
const answer = ref('')
const error = ref('')
const unlockedGate = ref(false)
const passport = ref<any>(null)
const busy = ref(false)
const message = ref('')

async function openGate() {
  error.value = ''
  if (Number(answer.value) !== VALUES[pick]) { error.value = 'That number is not right.'; return }
  unlockedGate.value = true
  try { passport.value = await api('/api/me/passport') } catch (e) { error.value = friendlyError(e) }
}
async function buy(item: string) {
  busy.value = true
  message.value = ''
  try { message.value = (await api('/api/me/purchases', { body: { item, current_password: password.value } })).message }
  catch (e) { useToast().fail(e); if ((e as ApiError).status === 403) unlockedGate.value = false }
  busy.value = false
}
</script>

<style scoped>
.narrow { max-width: 760px; }
.card { margin-bottom: 1rem; }
.choices { display: flex; gap: 0.6rem; flex-wrap: wrap; }
</style>
