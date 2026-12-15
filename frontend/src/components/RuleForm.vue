<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, ref, useId, watch } from 'vue'

import { setRule } from '@/api/control.js'
import { ruleOptions } from '@/lib/labels.js'

/** The rule for everybody about one thing that employees may change. */

const props = defineProps({
  companyId: { type: String, required: true },
  action: {
    type: /** @type {import('vue').PropType<import('@/api/control.js').Action>} */ (Object),
    required: true,
  },
  /** The rule as it is now; null means "ask me". */
  saved: { type: Object, default: null },
  currency: { type: String, required: true },
})

const emit = defineEmits(['saved'])

const ruleId = useId()
const limitId = useId()
const dayId = useId()

const rule = ref('ask')
/** In whole rupees (or another currency's main unit). */
const limit = ref(null)
/** The most this employee may do alone in one day, in whole rupees. */
const dayLimit = ref(null)
const sending = ref(false)
const error = ref('')
const done = ref(false)

const savedRule = computed(() => props.saved?.rule ?? 'ask')
const savedLimit = computed(() => {
  const minor = props.saved?.limit_amount_minor ?? null
  return minor === null ? null : minor / 100
})
const savedDay = computed(() => {
  const minor = props.saved?.limit_day_minor ?? null
  return minor === null ? null : minor / 100
})
watch(
  () => props.saved,
  () => {
    rule.value = savedRule.value
    limit.value = savedLimit.value
    dayLimit.value = savedDay.value
  },
  { immediate: true },
)

const takesLimit = computed(
  () => props.action.costs_money && ['allow', 'report'].includes(rule.value),
)
const changed = computed(
  () =>
    rule.value !== savedRule.value ||
    (takesLimit.value &&
      ((limit.value ?? null) !== savedLimit.value || (dayLimit.value ?? null) !== savedDay.value)),
)
watch([rule, limit, dayLimit], () => {
  if (changed.value) done.value = false
})

async function save() {
  if (sending.value || !changed.value) return
  sending.value = true
  error.value = ''
  try {
    const answer = await setRule(props.companyId, {
      tool_key: props.action.tool_key,
      rule: rule.value,
      limit_amount_minor:
        takesLimit.value && limit.value !== null ? Math.round(limit.value * 100) : null,
      limit_day_minor:
        takesLimit.value && dayLimit.value !== null ? Math.round(dayLimit.value * 100) : null,
      limit_quantities: props.saved?.limit_quantities ?? {},
    })
    done.value = true
    emit('saved', answer)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <form
    class="rule"
    @submit.prevent="save"
  >
    <h2>{{ action.label }}</h2>
    <div class="fields">
      <div class="field">
        <label :for="ruleId">When an employee wants this</label>
        <Select
          v-model="rule"
          :label-id="ruleId"
          :options="ruleOptions"
          option-label="label"
          option-value="value"
        />
      </div>
      <div
        v-if="takesLimit"
        class="field"
      >
        <label :for="limitId">But ask me above (may stay empty)</label>
        <InputNumber
          v-model="limit"
          :input-id="limitId"
          mode="currency"
          :currency="currency"
          locale="en-IN"
          :min="0"
          :max-fraction-digits="2"
          :min-fraction-digits="0"
        />
      </div>
      <div
        v-if="takesLimit"
        class="field"
      >
        <label :for="dayId">And ask me when a day adds up to more than (may stay empty)</label>
        <InputNumber
          v-model="dayLimit"
          :input-id="dayId"
          mode="currency"
          :currency="currency"
          locale="en-IN"
          :min="0"
          :max-fraction-digits="2"
          :min-fraction-digits="0"
        />
      </div>
      <Button
        type="submit"
        label="Save"
        :loading="sending"
        :disabled="!changed"
      />
    </div>
    <small
      v-if="rule === 'refuse'"
      class="muted"
    >Requests for this that wait for you are closed when you save.</small>
    <small
      v-else-if="rule !== 'ask'"
      class="muted"
    >Requests that wait for you already still need your answer.</small>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <p
      v-if="done"
      role="status"
    >
      Saved. This counts from now on.
    </p>
  </form>
</template>

<style scoped>
.rule {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1.25rem;
}

.fields {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
}

.field {
  min-width: min(100%, 15rem);
}
</style>
