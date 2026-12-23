<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, ref, useId } from 'vue'

import { changeList, newTextPlan } from '@/api/definitions.js'
import TextPlanEditor from '@/components/control/TextPlanEditor.vue'

/**
 * The text plan of a writing work (S47-09): ours or yours, and **Make your own**, which makes a
 * plan of the company's own from the plain template and opens its editor (S47-10's). The post
 * pins the version it is saved with (D304).
 *
 * Props: `companyId`, `plans` (the form's text plans). v-model: the plan's key. Emits `made`
 * with the new plan's line, so the form offers it.
 */

const plan = defineModel({ type: String, default: '' })
const props = defineProps({
  companyId: { type: String, required: true },
  plans: { type: Array, required: true },
})
const emit = defineEmits(['made'])

const id = useId()
const options = computed(() =>
  props.plans.map((each) => ({
    key: each.key,
    label: `${each.yours ? 'Yours' : 'Ours'}: ${each.title}`,
  })),
)

const making = ref(false)
const title = ref('')
/** The new plan, open in its editor */
const made = ref(null)
const busy = ref(false)
const problem = ref('')

async function make() {
  const name = title.value.trim()
  if (!name || busy.value) return
  busy.value = true
  problem.value = ''
  try {
    made.value = await newTextPlan(props.companyId, name)
    emit('made', made.value)
    plan.value = made.value.key
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = false
  }
}

async function saveMade(values) {
  busy.value = true
  problem.value = ''
  try {
    const saved = await changeList(props.companyId, 'text', made.value.key, values)
    emit('made', saved)
    plan.value = saved.key
    made.value = null
    making.value = false
    title.value = ''
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = false
  }
}

function back() {
  making.value = false
  made.value = null
  title.value = ''
  problem.value = ''
}
</script>

<template>
  <div class="plan-picker">
    <label
      :for="id"
      class="small-label"
    >Text plan</label>
    <Select
      v-model="plan"
      :input-id="id"
      :options="options"
      option-label="label"
      option-value="key"
      placeholder="Choose a text plan"
      class="wide"
    />
    <small class="muted">
      Ours are made for other posts and may not fit yours. Choose "Make your own" for a plan that fits.
    </small>
    <div
      v-if="making"
      class="maker"
    >
      <template v-if="!made">
        <label
          :for="`${id}-title`"
          class="small-label"
        >The name of your text plan</label>
        <div class="buttons">
          <InputText
            :id="`${id}-title`"
            v-model="title"
            maxlength="60"
            placeholder="For example: Instagram reply"
            @keydown.enter.prevent="make"
          />
          <Button
            label="Make it"
            size="small"
            :loading="busy"
            :disabled="!title.trim()"
            @click="make"
          />
          <Button
            label="Back"
            text
            size="small"
            severity="secondary"
            @click="back"
          />
        </div>
      </template>
      <template v-else>
        <p class="muted small">
          Say what it writes, how long, and words it never says. Save keeps it as your version.
        </p>
        <TextPlanEditor
          :list="made"
          :saving="busy"
          @save="saveMade"
        />
      </template>
      <Message
        v-if="problem"
        severity="error"
        size="small"
      >
        {{ problem }}
      </Message>
    </div>
    <Button
      v-else
      label="Make your own"
      text
      size="small"
      class="start"
      @click="making = true"
    />
  </div>
</template>

<style scoped>
.plan-picker {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.small-label {
  font-size: 0.875rem;
  color: var(--p-text-muted-color);
}

.wide {
  width: 100%;
}

.maker {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.75rem;
  border-radius: 8px;
  background: var(--p-surface-50);
}

.start {
  align-self: flex-start;
}

.small {
  font-size: 0.875rem;
}
</style>
