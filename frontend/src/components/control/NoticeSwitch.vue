<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'

import { getPush, switchOff, switchOn } from '@/api/push.js'

/** "Tell me when something waits": a notice on this phone or browser. Off until switched on. */

const state = ref(null)
const supported =
  typeof navigator !== 'undefined' && 'serviceWorker' in navigator && 'PushManager' in globalThis
const working = ref(false)
const error = ref('')

onMounted(async () => {
  try {
    state.value = await getPush()
  } catch (e) {
    error.value = e.message
  }
})

/** The server's key comes as base64url text; the browser wants bytes. */
function keyBytes(text) {
  const padded = text + '='.repeat((4 - (text.length % 4)) % 4)
  const raw = atob(padded.replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from(raw, (c) => c.charCodeAt(0))
}

async function turnOn() {
  working.value = true
  error.value = ''
  try {
    if ((await Notification.requestPermission()) !== 'granted') {
      error.value = 'The browser did not allow notices. You can allow them in its settings.'
      return
    }
    const registration = await navigator.serviceWorker.register('/sw.js')
    await navigator.serviceWorker.ready
    const subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: keyBytes(state.value.public_key),
    })
    state.value = await switchOn(subscription.toJSON())
  } catch (e) {
    error.value = e.message
  } finally {
    working.value = false
  }
}

async function turnOff() {
  working.value = true
  error.value = ''
  try {
    const registration = await navigator.serviceWorker?.getRegistration?.('/sw.js')
    const subscription = await registration?.pushManager.getSubscription()
    const endpoint = subscription?.endpoint ?? null
    await subscription?.unsubscribe()
    state.value = await switchOff(endpoint)
  } catch (e) {
    error.value = e.message
  } finally {
    working.value = false
  }
}
</script>

<template>
  <section
    v-if="state?.available || error"
    class="notice"
  >
    <h2>Tell me when something waits</h2>
    <p class="muted">
      You get a short notice on this phone: "Something waits for you in your company". It never shows
      an amount, and you always decide in the app.
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <p v-if="state?.available && !supported">
      This browser cannot show notices. On an iPhone, first add the app to the home screen.
    </p>
    <template v-else-if="state?.available">
      <Button
        v-if="state.on"
        label="Stop the notices"
        severity="secondary"
        outlined
        size="small"
        :loading="working"
        @click="turnOff"
      />
      <Button
        v-else
        label="Tell me when something waits"
        size="small"
        :loading="working"
        @click="turnOn"
      />
    </template>
  </section>
</template>

<style scoped>
.notice {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 1.5rem;
}
</style>
