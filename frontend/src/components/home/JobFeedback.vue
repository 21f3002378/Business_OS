<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { ref, useId } from 'vue'

import { thisWasWrong } from '@/api/tasks.js'
import JobCardEditor from '@/components/office/JobCardEditor.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'

/**
 * "This was wrong" on finished work: the CEO proposes a better job card, which the owner reads
 * and answers with a button. Without the AI's agreement the owner changes the job card by hand.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  taskId: { type: String, required: true },
})

const { openTask } = useOpenTask()
const id = useId()
const writing = ref(false)
const words = ref('')
const sending = ref(false)
const error = ref('')
/** Set when no AI may read: the job card of this employee opens, with the owner's words. */
const byHand = ref(null)

async function send() {
  const said = words.value.trim()
  if (sending.value || !said) return
  sending.value = true
  error.value = ''
  try {
    const started = await thisWasWrong(props.companyId, props.taskId, said)
    if (started.mode === 'ai') {
      // The proposal is a piece of work of the CEO: it opens here when it is ready
      writing.value = false
      openTask(started.task_id)
    } else {
      byHand.value = started
    }
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section class="feedback">
    <template v-if="byHand">
      <p>
        No AI may read this company, so the job card is yours to change. You wrote:
        “{{ byHand.words }}”
      </p>
      <JobCardEditor
        :company-id="companyId"
        :member-id="byHand.member_id"
      />
    </template>
    <template v-else-if="!writing">
      <Button
        type="button"
        label="This was wrong"
        severity="secondary"
        outlined
        size="small"
        @click="writing = true"
      />
      <small class="muted">The CEO then proposes a better job card. You decide.</small>
    </template>
    <form
      v-else
      @submit.prevent="send"
    >
      <label :for="id">What was wrong?</label>
      <Textarea
        :id="id"
        v-model="words"
        rows="3"
        maxlength="500"
        auto-resize
      />
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="submit"
          label="Ask for a better job card"
          size="small"
          :loading="sending"
          :disabled="!words.trim()"
        />
        <Button
          type="button"
          label="Not now"
          severity="secondary"
          text
          size="small"
          @click="writing = false"
        />
      </div>
    </form>
  </section>
</template>

<style scoped>
.feedback,
form {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
</style>
