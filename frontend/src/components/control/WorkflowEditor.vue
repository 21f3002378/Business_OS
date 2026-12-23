<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import Select from 'primevue/select'
import ToggleSwitch from 'primevue/toggleswitch'
import { computed, onBeforeUnmount, reactive, ref, useId, watch } from 'vue'

import { extraWaits, useWorkflowsStore, workflowValues } from '@/stores/definitions.js'

/**
 * **Make your own version** of a workflow (S47-10, D302): only what its file allows. The
 * settings within their bounds, the steps that may be switched off, and waits the owner adds
 * ("This step also waits for ..."); a wait the file set is never shown as removable. "What
 * changes" is asked from the server as the values change, at most once a second, and nothing is
 * saved until **Save as version N**.
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/definitions.js').WorkflowCard>} */
  card: { type: Object, required: true },
})

const emit = defineEmits(['saved', 'cancel'])

const workflows = useWorkflowsStore()
const id = useId()

const chosen = reactive({ settings: {}, on: {}, waits: {} })
const showWaits = ref(false)

function fill() {
  Object.assign(chosen, startChosen())
}
watch(() => props.card, fill, { immediate: true })

const values = computed(() => workflowValues(props.card, chosen))
/** What the owner sees before any change: the version in use. */
function startChosen() {
  return {
    settings: Object.fromEntries(props.card.settings.map((each) => [each.key, each.value])),
    on: Object.fromEntries(
      props.card.steps.filter((step) => step.optional).map((step) => [step.key, !step.off]),
    ),
    waits: Object.fromEntries(props.card.steps.map((step) => [step.key, extraWaits(step)])),
  }
}
const start = computed(() => JSON.stringify(workflowValues(props.card, startChosen())))
const asText = computed(() => JSON.stringify(values.value))
const changed = computed(() => asText.value !== start.value)

const switchable = computed(() => props.card.steps.filter((step) => step.optional))
const byKey = computed(() => Object.fromEntries(props.card.steps.map((step) => [step.key, step])))
const nameOf = (key) => byKey.value[key]?.name ?? key

/** Steps that may wait for one more: an earlier step or one at the same time, never itself. */
function candidates(step) {
  const taken = new Set([...step.fixed_after, ...(chosen.waits[step.key] ?? [])])
  return props.card.steps
    .filter((other) => other.key !== step.key && other.number <= step.number && !taken.has(other.key))
    .map((other) => ({ key: other.key, name: other.name }))
}
const waitable = computed(() =>
  props.card.steps.filter((step) => candidates(step).length || chosen.waits[step.key]?.length),
)

function addWait(step, key) {
  if (!key) return
  chosen.waits[step.key] = [...(chosen.waits[step.key] ?? []), key]
}
function dropWait(step, key) {
  chosen.waits[step.key] = chosen.waits[step.key].filter((each) => each !== key)
}

// --- What changes: asked from the server, at most once a second --------------------------------

const lines = ref([])
const problems = ref([])
/** The values the lines above belong to */
const shownFor = ref('')
let timer = null
let lastAt = 0
let controller = null

async function ask() {
  timer = null
  const text = asText.value
  lastAt = Date.now()
  controller?.abort()
  controller = new AbortController()
  try {
    const found = await workflows.preview(props.card.key, values.value, { signal: controller.signal })
    if (text !== asText.value) return
    lines.value = found.lines
    problems.value = found.problems
    shownFor.value = text
  } catch (e) {
    if (e?.name === 'AbortError' || text !== asText.value) return
    lines.value = []
    problems.value = [e.message]
    shownFor.value = text
  }
}

watch(
  asText,
  () => {
    clearTimeout(timer)
    timer = null
    if (!changed.value) {
      controller?.abort()
      lines.value = []
      problems.value = []
      shownFor.value = ''
      return
    }
    timer = setTimeout(ask, Math.max(400, 1000 - (Date.now() - lastAt)))
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  clearTimeout(timer)
  controller?.abort()
})

const current = computed(() => shownFor.value === asText.value)

// --- Save ----------------------------------------------------------------------------------------

const saving = ref(false)
const saveError = ref('')
const nextVersion = computed(() => props.card.version + 1)
const mayNotSave = computed(
  () => !changed.value || saving.value || (current.value && problems.value.length > 0),
)

async function save() {
  if (mayNotSave.value) return
  saving.value = true
  saveError.value = ''
  try {
    const saved = await workflows.save(props.card.key, values.value)
    emit('saved', saved)
  } catch (e) {
    saveError.value = e.message
  } finally {
    saving.value = false
  }
}

/** "From 1 to 60 days. It came with 7." */
const rangeLine = (setting) =>
  setting.unit_label
    ? `From ${setting.lowest} to ${setting.highest} ${setting.unit_label}. It came with ${setting.default}.`
    : `From ${setting.lowest} to ${setting.highest}. It came with ${setting.default}.`
</script>

<template>
  <form
    class="editor"
    :aria-labelledby="`${id}-title`"
    @submit.prevent="save"
  >
    <h3 :id="`${id}-title`">
      Your own version
    </h3>

    <section
      v-if="card.settings.length"
      class="part"
    >
      <h4>Settings</h4>
      <div
        v-for="setting in card.settings"
        :key="setting.key"
        class="setting"
      >
        <label :for="`${id}-${setting.key}`">{{ setting.label }}</label>
        <div class="number">
          <InputNumber
            v-model="chosen.settings[setting.key]"
            :input-id="`${id}-${setting.key}`"
            :min="setting.lowest"
            :max="setting.highest"
            :allow-empty="false"
            show-buttons
            button-layout="horizontal"
            input-class="big"
          />
          <span class="muted">{{ setting.unit_label }}</span>
        </div>
        <small class="muted">{{ rangeLine(setting) }}</small>
      </div>
    </section>

    <section
      v-if="switchable.length"
      class="part"
    >
      <h4>Steps you may switch off</h4>
      <div
        v-for="step in switchable"
        :key="step.key"
        class="switch"
      >
        <label :for="`${id}-on-${step.key}`">{{ step.name }}</label>
        <ToggleSwitch
          v-model="chosen.on[step.key]"
          :input-id="`${id}-on-${step.key}`"
        />
      </div>
    </section>

    <section
      v-if="waitable.length"
      class="part"
    >
      <Button
        v-if="!showWaits"
        label="This step also waits for ..."
        text
        size="small"
        class="quiet"
        @click="showWaits = true"
      />
      <template v-else>
        <h4>This step also waits for ...</h4>
        <p class="muted small">
          A step can wait for one more step. The waits it came with always stay.
        </p>
        <div
          v-for="step in waitable"
          :key="step.key"
          class="wait"
        >
          <strong>{{ step.name }}</strong>
          <ul
            v-if="chosen.waits[step.key]?.length"
            class="chips"
          >
            <li
              v-for="other in chosen.waits[step.key]"
              :key="other"
            >
              <span>Also waits for {{ nameOf(other) }}</span>
              <button
                type="button"
                class="x"
                :aria-label="`Take away: ${step.name} also waits for ${nameOf(other)}`"
                @click="dropWait(step, other)"
              >
                ×
              </button>
            </li>
          </ul>
          <Select
            v-if="candidates(step).length"
            :model-value="null"
            :options="candidates(step)"
            option-label="name"
            option-value="key"
            placeholder="Also waits for ..."
            :aria-label="`${step.name} also waits for`"
            fluid
            @update:model-value="(key) => addWait(step, key)"
          />
        </div>
      </template>
    </section>

    <section
      class="part changes"
      aria-live="polite"
    >
      <h4>What changes</h4>
      <p
        v-if="!changed"
        class="muted"
      >
        Change a setting or a step to see what changes.
      </p>
      <p
        v-else-if="!current"
        class="muted"
      >
        Looking...
      </p>
      <template v-else>
        <ul
          v-if="lines.length"
          data-own-words
        >
          <li
            v-for="(line, number) in lines"
            :key="number"
          >
            {{ line }}
          </li>
        </ul>
        <Message
          v-for="(problem, number) in problems"
          :key="`p${number}`"
          severity="warn"
        >
          {{ problem }}
        </Message>
      </template>
    </section>

    <Message
      v-if="saveError"
      severity="error"
    >
      {{ saveError }}
    </Message>

    <div class="buttons">
      <Button
        type="submit"
        :label="`Save as version ${nextVersion}`"
        :loading="saving"
        :disabled="mayNotSave"
      />
      <Button
        label="Cancel"
        severity="secondary"
        text
        :disabled="saving"
        @click="emit('cancel')"
      />
    </div>
  </form>
</template>

<style scoped>
.editor {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.part {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

h4 {
  margin: 0;
  font-size: 0.9375rem;
  font-weight: 600;
}

.setting {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.setting > label {
  font-weight: 500;
}

.number {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}

.number :deep(.big) {
  width: 4.5rem;
  font-size: 1.5rem;
  font-weight: 650;
  text-align: center;
}

.switch {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.wait {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.625rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.chips li {
  display: inline-flex;
  align-items: center;
  gap: 0.125rem;
  padding: 0.2rem 0.3rem 0.2rem 0.75rem;
  border-radius: 999px;
  background: var(--p-surface-100);
  font-size: 0.875rem;
}

.x {
  padding: 0 0.4rem;
  border: 0;
  border-radius: 1rem;
  background: none;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.x:focus-visible {
  outline: 2px solid var(--p-primary-color);
}

.changes ul {
  margin: 0;
  padding-left: 1.125rem;
}

.quiet {
  align-self: flex-start;
}

.small {
  font-size: 0.8125rem;
}
</style>
