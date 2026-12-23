<script setup>
import Message from 'primevue/message'
import { ref, useId, watch } from 'vue'

import { getOrderForm } from '@/api/forms.js'
import HistoryPanel from '@/components/versions/HistoryPanel.vue'

/** The questions a client is asked when they order, in their order (S34-04). Read only. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const form = ref(null)
const error = ref('')
const missing = ref(false)

const plain = (key) => key.replaceAll('_', ' ')

/** When a question is asked, in words (S38-03): "Only when What kind of video is shorts". */
function whenText(rule) {
  if (!rule || !form.value) return ''
  const other = form.value.fields.find((each) => each.key === rule.field)
  const name = other ? other.label : plain(rule.field)
  return rule.in ? `Only when ${name} is ${rule.in.map(plain).join(' or ')}` : `Only when ${name} is given`
}

/** The fields in order, each with the section it starts, when it starts a new one. */
function rows() {
  const sections = new Map((form.value?.sections ?? []).map((each) => [each.key, each]))
  let last = null
  return form.value.fields.map((field) => {
    const starts = field.section && field.section !== last ? sections.get(field.section) : null
    last = field.section ?? null
    return { field, starts, when: whenText(field.show_when) }
  })
}

async function load(companyId) {
  error.value = ''
  missing.value = false
  try {
    form.value = await getOrderForm(companyId)
  } catch (e) {
    // A company gets its form when a post that reads orders is added
    if (e.status === 404) missing.value = true
    else error.value = e.message
  }
}

watch(
  () => props.companyId,
  (companyId) => {
    form.value = null
    load(companyId)
  },
  { immediate: true },
)
</script>

<template>
  <section
    class="panel"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      Order form
    </h2>
    <p class="muted">
      The questions your clients are asked when they order.
    </p>
    <Message
      v-if="error"
      severity="error"
      :closable="false"
    >
      {{ error }}
    </Message>
    <p v-if="missing">
      No order form yet. It comes with the Receptionist.
    </p>
    <template v-if="form">
      <p>
        <strong>{{ form.title }}</strong>
        <span class="muted"> · version {{ form.version }}</span>
      </p>
      <ol class="order-form">
        <li
          v-for="{ field, starts, when } in rows()"
          :key="field.key"
        >
          <strong
            v-if="starts"
            class="section"
          >{{ starts.title }}</strong>
          <span class="label">{{ field.label }}</span>
          <span
            class="need"
            :class="{ needed: field.required }"
          >
            {{ field.required ? 'Needed' : 'If the client wants' }}
          </span>
          <span
            v-if="field.options?.length"
            class="muted options"
          >
            {{ field.options.map((each) => each.replaceAll('_', ' ')).join(' · ') }}
          </span>
          <span
            v-if="when"
            class="muted hint"
          >
            {{ when }}
          </span>
          <span
            v-if="field.hint"
            class="muted hint"
          >
            {{ field.hint }}
          </span>
        </li>
      </ol>
      <HistoryPanel
        :company-id="companyId"
        kind="form"
        :item-key="form.key"
        class="form-history"
        @went-back="load(companyId)"
      />
    </template>
  </section>
</template>

<style scoped>
.order-form {
  display: grid;
  gap: 0.75rem;
  padding-left: 1.25rem;
}

.order-form li {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 0.75rem;
  align-items: baseline;
}

.label {
  font-weight: 600;
}

.need {
  font-size: 0.875rem;
  color: var(--p-text-muted-color);
}

.need.needed {
  color: var(--p-primary-700);
}

.section {
  flex-basis: 100%;
  margin-top: 0.75rem;
}

.form-history {
  margin-top: 0.5rem;
}

.options,
.hint {
  flex-basis: 100%;
  font-size: 0.875rem;
}
</style>
