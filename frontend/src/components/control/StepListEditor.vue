<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import { computed, reactive, useId, watch } from 'vue'

/**
 * The company's own step list (S47-03, S47-10): its title and each step's title, days and who
 * can do it; steps added or taken away within the bounds. When a step is needed stays as the
 * file has it (code's). Emits `save` with the values; the panel sends them.
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/definitions.js').OneList>} */
  list: { type: Object, required: true },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['save'])

const id = useId()
const form = reactive({ title: '', steps: [] })
let made = 0

function fill() {
  form.title = props.list.body.title ?? ''
  form.steps = (props.list.body.steps ?? []).map((step) => ({
    row: step.key,
    key: step.key,
    title: step.title,
    days: step.days,
    skill: step.skill ?? '',
  }))
}
watch(() => props.list, fill, { immediate: true })

const bounds = computed(() => props.list.bounds)
const fields = computed(() => props.list.fields)
const days = computed(() => bounds.value.days ?? [1, 60])
const most = computed(() => bounds.value.steps?.[1] ?? 15)
const fewest = computed(() => bounds.value.steps?.[0] ?? 1)

function add() {
  made += 1
  form.steps.push({ row: `new-${made}`, key: null, title: '', days: days.value[0], skill: '' })
}

const drop = (row) => (form.steps = form.steps.filter((each) => each.row !== row))

function save() {
  emit('save', {
    title: form.title.trim(),
    steps: form.steps.map((step) => ({
      ...(step.key ? { key: step.key } : {}),
      title: step.title.trim(),
      days: step.days,
      skill: step.skill.trim(),
    })),
  })
}

const ready = computed(
  () =>
    form.title.trim() &&
    form.steps.length >= fewest.value &&
    form.steps.every((step) => step.title.trim() && Number.isInteger(step.days)),
)
</script>

<template>
  <form
    class="list-editor"
    @submit.prevent="save"
  >
    <label class="field">
      <span>{{ fields.title ?? 'Title' }}</span>
      <InputText
        v-model="form.title"
        :maxlength="bounds.title"
        fluid
      />
    </label>

    <ol class="rows">
      <li
        v-for="(step, number) in form.steps"
        :key="step.row"
        class="row"
      >
        <label class="field grow">
          <span>{{ fields.step ?? 'Step' }} {{ number + 1 }}</span>
          <InputText
            v-model="step.title"
            :maxlength="bounds.step_title"
            fluid
          />
        </label>
        <label class="field">
          <span :id="`${id}-days-${step.row}`">{{ fields.days ?? 'Days' }}</span>
          <InputNumber
            v-model="step.days"
            :min="days[0]"
            :max="days[1]"
            :allow-empty="false"
            :aria-labelledby="`${id}-days-${step.row}`"
            input-class="days"
          />
        </label>
        <label class="field">
          <span>{{ fields.skill ?? 'Who can do it' }}</span>
          <InputText
            v-model="step.skill"
            :maxlength="bounds.skill"
          />
        </label>
        <Button
          v-if="form.steps.length > fewest"
          label="Take away"
          text
          size="small"
          severity="secondary"
          class="drop"
          :aria-label="`Take away step ${number + 1}`"
          @click="drop(step.row)"
        />
      </li>
    </ol>

    <Button
      v-if="form.steps.length < most"
      label="Add a step"
      text
      size="small"
      class="add"
      @click="add"
    />

    <div class="buttons">
      <Button
        type="submit"
        label="Save"
        :loading="saving"
        :disabled="!ready || saving"
      />
    </div>
  </form>
</template>

<style scoped>
.list-editor {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.row {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.5rem;
  padding-bottom: 0.75rem;
  border-bottom: 1px solid var(--p-content-border-color);
}

.grow {
  flex: 1 1 100%;
}

.field > span {
  font-size: 0.875rem;
  font-weight: 500;
}

.row :deep(.days) {
  width: 5rem;
}

.drop {
  flex-shrink: 0;
  margin-left: auto;
  white-space: nowrap;
}

.add {
  align-self: flex-start;
}
</style>
