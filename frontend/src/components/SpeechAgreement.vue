<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'

import { getSpeechAgreement, setSpeechAgreement } from '@/api/agreement.js'
import { useSessionStore } from '@/stores/session.js'

/** Speaking and listening in a real company: says where the sound goes, and asks first. */

const props = defineProps({ companyId: { type: String, required: true } })

const session = useSessionStore()
const state = ref(null)
const working = ref(false)
const error = ref('')

onMounted(async () => {
  try {
    state.value = await getSpeechAgreement(props.companyId)
  } catch (e) {
    error.value = e.message
  }
})

/** @param {boolean} agreed */
async function decide(agreed) {
  working.value = true
  error.value = ''
  try {
    state.value = await setSpeechAgreement(props.companyId, {
      agreed,
      version: state.value.version,
    })
    // The buttons of the whole app look at the list of companies
    await session.load()
  } catch (e) {
    error.value = e.message
  } finally {
    working.value = false
  }
}
</script>

<template>
  <section
    v-if="state?.needed || error"
    class="speech"
  >
    <h2>Speaking and listening</h2>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <template v-if="state">
      <p>{{ state.text }}</p>
      <p v-if="state.agreed">
        <strong>On.</strong> The microphone and the voice buttons work in this company.
      </p>
      <p v-else>
        <strong>Off.</strong> The microphone and the voice buttons are hidden in this company.
      </p>
      <Button
        v-if="state.agreed"
        label="Take it back"
        severity="secondary"
        outlined
        size="small"
        :loading="working"
        @click="decide(false)"
      />
      <Button
        v-else
        label="I agree: switch speaking on"
        size="small"
        :loading="working"
        @click="decide(true)"
      />
    </template>
  </section>
</template>

<style scoped>
.speech {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.5rem;
  margin-top: 1.5rem;
}
</style>
