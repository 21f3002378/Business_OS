<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, shallowRef } from 'vue'

import { getAgreement, setAgreement } from '@/api/agreement.js'
import { formatMoment } from '@/lib/format.js'

/** May the AI service read this real company? Off at the start, and "no" is as easy as "yes". */

const props = defineProps({
  companyId: { type: String, required: true },
})

/** @type {import('vue').ShallowRef<import('@/api/agreement.js').Agreement | null>} */
const state = shallowRef(null)
const terms = computed(() => state.value?.terms)
/** 'yes' or 'no' while the server works on it. */
const sending = ref(null)
const error = ref('')
/** After a "no, thanks" the text folds up until the owner opens it again. */
const reading = ref(true)

async function load() {
  try {
    state.value = await getAgreement(props.companyId)
  } catch {
    // Nothing is sent without an agreement, so a missing answer changes nothing
  }
}
load()

/** @param {boolean} agreed */
async function answer(agreed) {
  if (sending.value) return
  if (!agreed && !state.value.agreed) {
    reading.value = false
    return
  }
  sending.value = agreed ? 'yes' : 'no'
  error.value = ''
  try {
    state.value = await setAgreement(props.companyId, { agreed, version: terms.value.version })
    reading.value = true
  } catch (e) {
    error.value = e.message
    // The text is a new one by now
    if (e.status === 409) await load()
  } finally {
    sending.value = null
  }
}
</script>

<template>
  <section
    v-if="state?.needed"
    id="ai"
    class="panel agreement"
  >
    <h2>May the AI read this company?</h2>
    <p
      v-if="state.agreed"
      role="status"
    >
      <strong>Yes.</strong> You allowed {{ terms.service }} {{ formatMoment(state.agreed_at) }}.
    </p>
    <p v-else>
      <strong>No.</strong> Your AI employees work without AI here: they calculate everything, and write
      in plain standard words.
    </p>

    <template v-if="!state.agreed && reading">
      <p>
        If you allow it, they can read enquiries and write letters and reports for you. For that, parts
        of your records are sent to {{ terms.service }}, the AI of {{ terms.company }}.
      </p>
      <dl>
        <dt>What is sent</dt>
        <dd>
          Amounts, dates, goods, the text of enquiries, and what you write to your employees.
          <template v-if="terms.also_sends?.length">
            <span
              v-for="line in terms.also_sends"
              :key="line"
            > {{ line }}</span>
          </template>
        </dd>
        <dt>What is taken out first</dt>
        <dd>
          The names, phone numbers and email addresses of your customers and suppliers. But a name that
          is not in your contact list can slip through, for example in the text of an enquiry.
        </dd>
        <dt>What {{ terms.company }} says</dt>
        <dd>
          <ul>
            <li
              v-for="promise in terms.promises"
              :key="promise"
            >
              {{ promise }}
            </li>
          </ul>
          <a
            v-for="link in terms.links"
            :key="link.url"
            :href="link.url"
            target="_blank"
            rel="noopener noreferrer"
          >{{ link.label }}</a>
        </dd>
        <dt>What you say with your yes</dt>
        <dd>That you may share these records. Laws on customer data also count for you.</dd>
      </dl>
    </template>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div class="buttons">
      <template v-if="state.agreed">
        <Button
          label="Stop it"
          severity="secondary"
          outlined
          size="small"
          :loading="sending === 'no'"
          @click="answer(false)"
        />
        <small class="muted">From then on nothing more is sent.</small>
      </template>
      <template v-else-if="reading">
        <Button
          label="Yes, allow it"
          severity="secondary"
          outlined
          size="small"
          :loading="sending === 'yes'"
          @click="answer(true)"
        />
        <Button
          label="No"
          severity="secondary"
          outlined
          size="small"
          :disabled="sending !== null"
          @click="answer(false)"
        />
        <small class="muted">You can change this at any time.</small>
      </template>
      <button
        v-else
        type="button"
        class="link-button"
        @click="reading = true"
      >
        Read about it again
      </button>
    </div>
  </section>
</template>

<style scoped>
.agreement {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  max-width: 48rem;
  padding: 1.25rem;
}

dl {
  margin: 0;
}

dt {
  margin-top: 0.5rem;
  font-weight: 600;
}

dd {
  margin: 0;
}

ul {
  margin: 0;
  padding-left: 1.125rem;
}

a {
  margin-right: 1rem;
  color: var(--p-primary-color);
}
</style>
