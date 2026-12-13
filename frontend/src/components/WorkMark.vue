<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, nextTick, ref, useId } from 'vue'

import { markTask } from '@/api/tasks.js'

/** The owner says whether finished work was good. It counts on the employee's profile. */

const props = defineProps({
  companyId: { type: String, required: true },
  task: {
    type: /** @type {import('vue').PropType<import('@/api/tasks.js').TaskDetail>} */ (Object),
    required: true,
  },
})

const emit = defineEmits(['marked'])

const noteId = useId()
const input = ref(null)
const writing = ref(false)
const note = ref('')
const sending = ref(null)
const error = ref('')

const said = computed(() => {
  const { owner_mark: mark, owner_note: why } = props.task
  if (mark === 'right') return 'You marked this as right.'
  return mark === 'wrong' ? `You marked this as wrong: ${why}` : ''
})

async function write() {
  writing.value = true
  note.value = props.task.owner_note ?? ''
  error.value = ''
  await nextTick()
  input.value?.$el.focus()
}

/** @param {'right' | 'wrong'} mark */
async function send(mark) {
  if (sending.value) return
  const why = note.value.trim()
  if (mark === 'wrong' && !why) {
    error.value = 'Say what was wrong, so that it can get better.'
    return
  }
  sending.value = mark
  error.value = ''
  try {
    await markTask(props.companyId, props.task.id, mark, mark === 'wrong' ? why : undefined)
    writing.value = false
    emit('marked')
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = null
  }
}
</script>

<template>
  <section class="mark">
    <p aria-live="polite">
      {{ said || 'Was this good work?' }}
    </p>
    <form
      v-if="writing"
      class="field"
      @submit.prevent="send('wrong')"
    >
      <label :for="noteId">What was wrong?</label>
      <Textarea
        :id="noteId"
        ref="input"
        v-model="note"
        rows="2"
        maxlength="500"
        auto-resize
      />
      <div class="buttons">
        <Button
          type="submit"
          label="Mark as wrong"
          size="small"
          :loading="sending !== null"
        />
        <Button
          type="button"
          label="Back"
          severity="secondary"
          text
          size="small"
          :disabled="sending !== null"
          @click="writing = false"
        />
      </div>
    </form>
    <div
      v-else
      class="buttons"
    >
      <Button
        v-if="task.owner_mark !== 'right'"
        label="Right"
        severity="secondary"
        outlined
        size="small"
        :loading="sending === 'right'"
        @click="send('right')"
      />
      <Button
        :label="task.owner_mark === 'wrong' ? 'Change my words' : 'Wrong'"
        severity="secondary"
        outlined
        size="small"
        :disabled="sending !== null"
        @click="write"
      />
    </div>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.mark {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  overflow-wrap: anywhere;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
