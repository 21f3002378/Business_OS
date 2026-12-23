<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { registrationOpen } from '@/api/auth.js'
import BrandMark from '@/components/frame/BrandMark.vue'
import { safeRedirect } from '@/lib/redirect.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const email = ref('')
const password = ref('')
const error = ref('')
const busy = ref(false)
const sessionEnded = route.query.expired === '1'
const canRegister = ref(false)
onMounted(async () => {
  try {
    canRegister.value = (await registrationOpen()).open
  } catch {
    canRegister.value = false
  }
})

async function submit() {
  error.value = ''
  if (!email.value.trim() || !password.value) {
    error.value = 'Enter your email and password.'
    return
  }
  if (!/^\S+@\S+\.\S+$/.test(email.value.trim())) {
    error.value = 'That does not look like an email address.'
    return
  }
  busy.value = true
  try {
    await session.login(email.value.trim(), password.value)
    await router.replace(safeRedirect(route.query.redirect))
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
        Log in to run your business with your AI team.
      </template>
      <template #content>
        <form
          class="form"
          novalidate
          @submit.prevent="submit"
        >
          <Message
            v-if="sessionEnded && !error"
            severity="info"
          >
            Your session ended. Please log in again.
          </Message>
          <Message
            v-if="error"
            severity="error"
          >
            {{ error }}
          </Message>

          <div class="field">
            <label for="login-email">Email</label>
            <InputText
              id="login-email"
              v-model="email"
              type="email"
              autocomplete="username"
              fluid
            />
          </div>

          <div class="field">
            <label for="login-password">Password</label>
            <Password
              v-model="password"
              input-id="login-password"
              :feedback="false"
              toggle-mask
              :input-props="{ autocomplete: 'current-password' }"
              fluid
            />
          </div>

          <Button
            type="submit"
            label="Log in"
            :loading="busy"
            fluid
          />
          <p
            v-if="canRegister"
            class="register-link"
          >
            New here? <RouterLink :to="{ name: 'register' }">Make your login</RouterLink>
          </p>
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
