<script setup>
import Message from 'primevue/message'
import { ref, useId, watch } from 'vue'

import { getOrderForm } from '@/api/forms.js'

/** The questions a client is asked when they order, in their order (S34-04). Read only. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const form = ref(null)
const error = ref('')
const missing = ref(false)

watch(
  () => props.companyId,
  async (companyId) => {
    error.value = ''
    form.value = null
    missing.value = false
    try {
      form.value = await getOrderForm(companyId)
    } catch (e) {
      // A company gets its form when a post that reads orders is added
      if (e.status === 404) missing.value = true
      else error.value = e.message
    }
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
          v-for="field in form.fields"
          :key="field.key"
        >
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
            v-if="field.hint"
            class="muted hint"
          >
            {{ field.hint }}
          </span>
        </li>
      </ol>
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

.options,
.hint {
  flex-basis: 100%;
  font-size: 0.875rem;
}
</style>
