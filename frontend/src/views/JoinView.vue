<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { acceptLink, lookAtLink } from '@/api/people.js'
import BrandMark from '@/components/frame/BrandMark.vue'
import { useSessionStore } from '@/stores/session.js'

/**
 * The page behind a link from the owner: "/join#<token>". The token stays after the "#", so no
 * server writes it into a log, and it is taken out of the address bar as soon as it is read.
 */

const session = useSessionStore()
const router = useRouter()

const token = ref('')
const found = ref(null)
const email = ref('')
const password = ref('')
const again = ref('')
const error = ref('')
const busy = ref(false)
const finished = ref(false)

onMounted(async () => {
  token.value = decodeURIComponent(window.location.hash.replace(/^#/, ''))
  history.replaceState(null, '', window.location.pathname)
  if (!token.value) {
    error.value = 'This link is not complete. Ask for a new one.'
    return
  }
  try {
    // Somebody who is logged in already may join with that login
    await session.ensureLoaded().catch(() => {})
    found.value = await lookAtLink(token.value)
    email.value = found.value.email ?? ''
  } catch (e) {
    error.value = e.message
  }
})

/** A person who is logged in already joins with the login they have. */
async function joinWithMyLogin() {
  error.value = ''
  busy.value = true
  try {
    await acceptLink({ token: token.value })
    await session.load()
    await router.replace({ name: 'home' })
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function submit() {
  error.value = ''
  if (!password.value || password.value !== again.value) {
    error.value = 'Write the same password twice.'
    return
  }
  busy.value = true
  try {
    await acceptLink({ token: token.value, email: email.value.trim() || undefined, password: password.value })
    if (found.value.kind === 'staff') {
      await session.login(email.value.trim(), password.value)
      await router.replace({ name: 'home' })
    } else {
      finished.value = true
    }
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="login">
    <Card class="login-card">
      <template #title>
        <div class="login-brand">
          <BrandMark :size="32" />
          <h1>BusinessOS</h1>
        </div>
      </template>
      <template #subtitle>
        <template v-if="found?.kind === 'staff'">
          {{ found.person_name }}, you are asked to join {{ found.company_name }}.
        </template>
        <template v-else-if="found?.kind === 'owner'">
          Choose a password for {{ found.email }}.
        </template>
        <template v-else-if="found">
          Choose a new password, {{ found.person_name }}.
        </template>
      </template>
      <template #content>
        <Message
          v-if="error"
          severity="error"
        >
          {{ error }}
        </Message>
        <p v-if="error && !found">
          <RouterLink :to="{ name: 'login' }">
            Back to log in
          </RouterLink>
        </p>
        <p v-if="finished">
          Your password is changed.
          <RouterLink :to="{ name: 'login' }">
            Log in
          </RouterLink>
        </p>
        <div
          v-else-if="found?.kind === 'staff' && session.isLoggedIn"
          class="form"
        >
          <p>You are logged in as {{ session.user.email }}. Join {{ found.company_name }} with this login?</p>
          <Button
            :label="`Join ${found.company_name}`"
            :loading="busy"
            @click="joinWithMyLogin"
          />
        </div>
        <form
          v-else-if="found"
          class="form"
          novalidate
          @submit.prevent="submit"
        >
          <div class="field">
            <label for="join-email">Email</label>
            <InputText
              id="join-email"
              v-model="email"
              type="email"
              autocomplete="username"
              :disabled="found.kind !== 'staff'"
              fluid
            />
          </div>
          <div class="field">
            <label for="join-password">{{ found.kind === 'staff' ? 'Password' : 'New password' }} (at least 10 characters)</label>
            <Password
              v-model="password"
              input-id="join-password"
              :feedback="false"
              toggle-mask
              autocomplete="new-password"
              fluid
            />
          </div>
          <div class="field">
            <label for="join-again">The same password again</label>
            <Password
              v-model="again"
              input-id="join-again"
              :feedback="false"
              autocomplete="new-password"
              fluid
            />
          </div>
          <Button
            type="submit"
            :label="found.kind === 'staff' ? 'Join' : 'Save the password'"
            :loading="busy"
          />
        </form>
      </template>
    </Card>
  </main>
</template>

<style scoped>
.login {
  display: grid;
  place-items: center;
  min-height: 100vh;
  padding: 1.5rem;
}

.login-card {
  width: min(100%, 24rem);
}

.login-brand {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}
</style>
