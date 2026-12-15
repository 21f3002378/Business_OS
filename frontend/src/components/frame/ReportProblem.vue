<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { ref, useId } from 'vue'
import { useRoute } from 'vue-router'

import { sendReport } from '@/api/report.js'

/** "Report a problem": the page, the browser and the owner's words go to the control room. */

const route = useRoute()
const textId = useId()
const writing = ref(false)
const words = ref('')
const sending = ref(false)
const sent = ref(false)
const error = ref('')

async function send() {
  if (sending.value) return
  if (!words.value.trim()) {
    error.value = 'Write a few words about what went wrong.'
    return
  }
  sending.value = true
  error.value = ''
  try {
    await sendReport(route.path, words.value)
    sent.value = true
    words.value = ''
    writing.value = false
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="report">
    <Message
      v-if="sent"
      severity="success"
      size="small"
    >
      Thank you. We read every report.
    </Message>
    <form
      v-if="writing"
      @submit.prevent="send"
    >
      <label :for="textId">What went wrong?</label>
      <Textarea
        :id="textId"
        v-model="words"
        rows="3"
        maxlength="1000"
      />
      <small class="muted">
        We get this page, the time, your browser and your words, and nothing from your business.
      </small>
      <Message
        v-if="error"
        severity="error"
        size="small"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="submit"
          label="Send"
          size="small"
          :loading="sending"
        />
        <Button
          type="button"
          label="Back"
          severity="secondary"
          text
          size="small"
          @click="writing = false"
        />
      </div>
    </form>
    <Button
      v-else
      label="Report a problem"
      severity="secondary"
      text
      size="small"
      @click="((writing = true), (sent = false))"
    />
  </div>
</template>

<style scoped>
.report {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.5rem 0.75rem;
}

form {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.buttons {
  display: flex;
  gap: 0.5rem;
}
</style>
