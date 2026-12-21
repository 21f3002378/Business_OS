<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'

import { answerProposal, getProposal } from '@/api/tasks.js'

/** What the CEO proposes for a job card: the lines before and after. Nothing changes without a yes. */

const props = defineProps({
  companyId: { type: String, required: true },
  taskId: { type: String, required: true },
})
const emit = defineEmits(['answered'])

/** @type {import('vue').Ref<import('@/api/tasks.js').JobProposal | null>} */
const found = ref(null)
const error = ref('')
const busy = ref('')
const result = ref('')

const WHAT = {
  add_duty: 'New duty',
  change_duty: 'Duty changed',
  add_limit: 'New “do not”',
  remove_own_limit: 'A “do not” taken away',
}

async function load() {
  try {
    found.value = await getProposal(props.companyId, props.taskId)
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)

/** @param {'yes' | 'no'} answer */
async function answer(answer) {
  if (busy.value) return
  busy.value = answer
  error.value = ''
  try {
    await answerProposal(props.companyId, props.taskId, answer)
    result.value =
      answer === 'yes' ? 'Done. The job card has a new version.' : 'Nothing was changed.'
    await load()
    emit('answered')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section
    v-if="found"
    class="proposal"
    aria-label="A better job card"
  >
    <h3>A better job card for {{ found.member_name }}</h3>
    <p class="muted">
      You said: “{{ found.words }}”
    </p>
    <ul class="plain">
      <li
        v-for="(change, index) in found.changes"
        :key="index"
      >
        <strong>{{ WHAT[change.op] ?? change.op }}</strong>
        <p v-if="change.before">
          Before: “{{ change.before }}”
        </p>
        <p v-if="change.text">
          After: “{{ change.text }}”
        </p>
        <small class="muted">{{ change.reason }}</small>
      </li>
    </ul>
    <p
      v-if="found.answer"
      role="status"
    >
      {{ result || (found.answer === 'yes' ? 'You said yes.' : 'You said no.') }}
    </p>
    <div
      v-else
      class="buttons"
    >
      <Button
        label="Yes, change the job card"
        size="small"
        :loading="busy === 'yes'"
        :disabled="Boolean(busy)"
        @click="answer('yes')"
      />
      <Button
        label="No"
        severity="secondary"
        outlined
        size="small"
        :disabled="Boolean(busy)"
        @click="answer('no')"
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
