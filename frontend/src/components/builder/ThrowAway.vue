<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref } from 'vue'

import { throwAway } from '@/api/builder.js'
import { useSessionStore } from '@/stores/session.js'

/** A description that leads to no company. The owner is asked once more. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['gone'])

const session = useSessionStore()
const confirming = ref(false)
const sending = ref(false)
const error = ref('')

async function confirm() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  try {
    await throwAway(props.companyId)
    emit('gone')
    session.forgetDraft(props.companyId)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <div class="throw-away">
    <template v-if="confirming">
      <span>Throw this description away?</span>
      <Button
        label="Yes, throw it away"
        severity="danger"
        outlined
        size="small"
        :loading="sending"
        @click="confirm"
      />
      <Button
        label="Keep it"
        severity="secondary"
        text
        size="small"
        :disabled="sending"
        @click="confirming = false"
      />
    </template>
    <Button
      v-else
      label="Throw away"
      severity="secondary"
      text
      size="small"
      @click="confirming = true"
    />
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </div>
</template>

<style scoped>
.throw-away {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
