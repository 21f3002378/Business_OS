<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref } from 'vue'

import { getModelLevel, setModelLevel } from '@/api/members.js'

/** How strong the AI of this employee is, with the price in credits before the owner chooses. */

const props = defineProps({
  companyId: { type: String, required: true },
  memberId: { type: String, required: true },
})

/** @type {import('vue').Ref<import('@/api/members.js').LevelChoice | null>} */
const choice = ref(null)
const error = ref('')
const busy = ref(false)

async function load() {
  try {
    choice.value = await getModelLevel(props.companyId, props.memberId)
  } catch {
    // Nothing is shown when the choice cannot be read
  }
}
load()

/** @param {'light' | 'normal' | 'strong'} level */
async function choose(level) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    choice.value = await setModelLevel(props.companyId, props.memberId, level)
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section
    v-if="choice?.options.length"
    class="level"
  >
    <h3>How strong is the AI</h3>
    <p class="muted">
      Only with Claude. A stronger AI costs more credits for the same work.
    </p>
    <div
      class="buttons"
      role="group"
      aria-label="How strong is the AI"
    >
      <Button
        v-for="option in choice.options"
        :key="option.level"
        type="button"
        :label="`${option.label}: ${option.credits} credits for a report`"
        size="small"
        :severity="choice.level === option.level ? 'primary' : 'secondary'"
        :outlined="choice.level !== option.level"
        :aria-pressed="choice.level === option.level"
        :disabled="busy"
        @click="choose(option.level)"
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
