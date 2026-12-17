<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref, shallowRef, watch } from 'vue'

import { getAgreement, setAgreement } from '@/api/agreement.js'

/**
 * Aditi may not read a real company until its owner says yes (D68, S30-02). Instead of a refusal
 * the owner sees this card, with the promises and one button.
 */

const props = defineProps({
  companyId: { type: String, required: true },
})
const emit = defineEmits(['allowed'])

/** @type {import('vue').ShallowRef<import('@/api/agreement.js').Agreement | null>} */
const state = shallowRef(null)
const sending = ref(false)
const error = ref('')

async function load() {
  try {
    state.value = await getAgreement(props.companyId)
  } catch {
    // Nothing is sent without the yes, so a missing answer changes nothing
    state.value = null
  }
}
watch(() => props.companyId, load, { immediate: true })

async function allow() {
  if (sending.value || !state.value?.terms) return
  sending.value = true
  error.value = ''
  try {
    state.value = await setAgreement(props.companyId, {
      agreed: true,
      version: state.value.terms.version,
    })
    emit('allowed')
  } catch (e) {
    error.value = e.message
    // The text is a new one by now
    if (e.status === 409) await load()
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section
    v-if="state?.needed && !state.agreed"
    class="allow panel"
  >
    <h3>Aditi may not read your company yet</h3>
    <p>
      Until you allow it, she answers only simple questions. If you allow it, parts of your records
      are sent to {{ state.terms.service }}, the AI of {{ state.terms.company }}. The names, phone
      numbers and email addresses of your customers are taken out first.
    </p>
    <ul>
      <li
        v-for="promise in state.terms.promises"
        :key="promise"
      >
        {{ promise }}
      </li>
    </ul>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div class="buttons">
      <Button
        label="Allow"
        :loading="sending"
        @click="allow"
      />
      <RouterLink to="/control/this-company#ai">
        What does this mean?
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.allow {
  margin-bottom: 0.75rem;
}

.allow h3 {
  margin: 0 0 0.5rem;
}
</style>
