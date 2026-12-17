<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import RadioButton from 'primevue/radiobutton'
import { computed, ref, useId } from 'vue'

import { useRemembered } from '@/composables/useRemembered.js'

/**
 * What the text left open, with yes or no. Without an AI: everything we can ask, as boxes
 * to tick.
 */

const props = defineProps({
  plan: {
    type: /** @type {import('vue').PropType<import('@/api/builder.js').Plan>} */ (Object),
    required: true,
  },
  sending: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['answered'])

const id = useId()
const keys = () => props.plan.questions.map((question) => question.key)
// What was ticked is there again after a reload, as long as the questions are the same
const { value: answers, forget } = useRemembered(
  `answers.${props.plan.company_id}`,
  () => Object.fromEntries(props.plan.questions.map(({ key, answer }) => [key, answer])),
  (remembered) => keys().join() === Object.keys(remembered).join(),
)
const missing = ref(false)

const GROUPS = [
  { key: 'line', title: 'What does your business do?' },
  { key: 'department', title: 'What else is part of it?' },
  { key: 'limit', title: 'Where does somebody have to be careful?' },
]
/** By hand, a question shows only when a kind of business it fits is ticked (S30-03). */
function fits(question) {
  const lines = question.lines ?? []
  if (!props.plan.by_hand || question.group === 'line' || !lines.length) return true
  return lines.some((line) => answers.value[`line:${line}`])
}
const groups = computed(() =>
  GROUPS.map((group) => ({
    ...group,
    questions: props.plan.questions.filter(
      (question) => question.group === group.key && fits(question),
    ),
  })).filter((group) => group.questions.length),
)

function send() {
  if (props.sending) return
  missing.value =
    !props.plan.by_hand && props.plan.questions.some(({ key }) => answers.value[key] === null)
  if (missing.value) return
  // A question that is hidden sends no answer
  const shown = new Set(
    groups.value.flatMap((group) => group.questions.map((question) => question.key)),
  )
  emit(
    'answered',
    Object.fromEntries(
      Object.entries(answers.value)
        .filter(([key]) => !props.plan.by_hand || shown.has(key))
        .map(([key, yes]) => [key, Boolean(yes)]),
    ),
    forget,
  )
}
</script>

<template>
  <form
    class="form"
    @submit.prevent="send"
  >
    <template v-if="plan.by_hand">
      <p>Tick what is true for your business.</p>
      <fieldset
        v-for="group in groups"
        :key="group.key"
      >
        <legend>{{ group.title }}</legend>
        <div
          v-for="question in group.questions"
          :key="question.key"
          class="check-field"
        >
          <Checkbox
            v-model="answers[question.key]"
            :input-id="`${id}-${question.key}`"
            binary
          />
          <label :for="`${id}-${question.key}`">{{ question.text }}</label>
        </div>
      </fieldset>
    </template>
    <template v-else>
      <p>
        {{ plan.head_name }} read your description.
        {{ plan.questions.length === 1 ? 'One question is open:' : `${plan.questions.length} questions are open:` }}
        <span class="field-help">Have you not started yet? Then answer as it will be.</span>
      </p>
      <fieldset
        v-for="question in plan.questions"
        :key="question.key"
      >
        <legend>{{ question.text }}</legend>
        <div class="yes-no">
          <span
            v-for="[label, value] in [['Yes', true], ['No', false]]"
            :key="label"
          >
            <RadioButton
              v-model="answers[question.key]"
              :input-id="`${id}-${question.key}-${label}`"
              :name="`${id}-${question.key}`"
              :value="value"
            />
            <label :for="`${id}-${question.key}-${label}`">{{ label }}</label>
          </span>
        </div>
      </fieldset>
    </template>

    <Message
      v-if="missing || error"
      severity="error"
    >
      {{ missing ? 'Please answer every question with yes or no.' : error }}
    </Message>
    <div class="buttons">
      <Button
        type="submit"
        label="Show me my company"
        :loading="sending"
      />
      <slot />
    </div>
  </form>
</template>

<style scoped>
fieldset {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  margin: 0;
  padding: 0;
  border: 0;
  min-width: 0;
}

legend {
  margin-bottom: 0.625rem;
  padding: 0;
  font-weight: 600;
}

.check-field label {
  font-weight: 400;
}

.yes-no {
  display: flex;
  gap: 1.5rem;
}

.yes-no span {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
}
</style>
