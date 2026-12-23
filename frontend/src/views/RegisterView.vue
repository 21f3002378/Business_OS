<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import { ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { registerOwner } from '@/api/auth.js'
import BrandMark from '@/components/frame/BrandMark.vue'
import { useSessionStore } from '@/stores/session.js'

/** An owner makes their own login. It works only while the admin has opened registration. */

const session = useSessionStore()
const router = useRouter()

const email = ref('')
const password = ref('')
const again = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  if (!email.value.trim() || !password.value) {
    error.value = 'Write your email and a password.'
    return
  }
  if (password.value !== again.value) {
    error.value = 'The two passwords are not the same.'
    return
  }
  busy.value = true
  try {
    await registerOwner({ email: email.value.trim(), password: password.value })
    await session.login(email.value.trim(), password.value)
    await router.replace('/')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="register">
    <Card class="register-card">
      <template #title>
        <div class="register-brand">
          <BrandMark :size="32" />
          <h1>Make your login</h1>
        </div>
      </template>
      <template #content>
        <form
          class="form"
          novalidate
          @submit.prevent="submit"
        >
          <Message
            v-if="error"
            severity="error"
          >
            {{ error }}
          </Message>
          <div class="field">
            <label for="register-email">Email</label>
            <InputText
              id="register-email"
              v-model="email"
              type="email"
              autocomplete="username"
              fluid
            />
          </div>
          <div class="field">
            <label for="register-password">Password (at least 10 characters)</label>
            <Password
              v-model="password"
              input-id="register-password"
              :feedback="false"
              toggle-mask
              :input-props="{ autocomplete: 'new-password' }"
              fluid
            />
          </div>
          <div class="field">
            <label for="register-again">The same password again</label>
            <Password
              v-model="again"
              input-id="register-again"
              :feedback="false"
              toggle-mask
              :input-props="{ autocomplete: 'new-password' }"
              fluid
            />
          </div>
          <Button
            type="submit"
            label="Make my login"
            :loading="busy"
            fluid
          />
          <p>Have a login already? <RouterLink :to="{ name: 'login' }">Log in</RouterLink></p>
        </form>
      </template>
    </Card>
  </main>
</template>

<style scoped>
.register {
  display: grid;
  place-items: center;
  min-height: 100vh;
  padding: 1.5rem;
}
.register-card {
  width: min(100%, 24rem);
}
.register-brand {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}
</style>
