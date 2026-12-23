<script setup>
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import ToggleSwitch from 'primevue/toggleswitch'
import { computed, useId } from 'vue'

import { ANSWER, CHECK, FILL, SORT, WRITE, newWork, thenPair } from '@/stores/ownPosts.js'

import PlanPicker from './PlanPicker.vue'
import SortsEditor from './SortsEditor.vue'

/**
 * **What it does** (S47-09): the kinds of work that exist, each with its score from our exams
 * ("Tested: 19 of 20"). The owner ticks one to three; each opens its settings. "Then write a
 * reply with what it sorted" joins a sort and a write, and a writing work may run by a schedule.
 * No code anywhere: only choices from lists and the owner's words (D122).
 *
 * Props: `form` (the server's form), `companyId`. v-model: the draft (`works`, `then`,
 * `schedule`). Emits `plan-made` with a new text plan's line.
 */

const draft = defineModel({ type: Object, required: true })
const props = defineProps({
  form: { type: Object, required: true },
  companyId: { type: String, required: true },
})
defineEmits(['plan-made'])

const id = useId()
const bounds = computed(() => props.form.bounds ?? {})
const most = computed(() => bounds.value.works?.[1] ?? 3)
const order = computed(() => props.form.abilities.map((each) => each.key))

const workOf = (ability) => draft.value.works.find((work) => work.ability === ability) ?? null
const full = computed(() => draft.value.works.length >= most.value)

function toggle(ability, on) {
  const works = draft.value.works.filter((work) => work.ability !== ability)
  if (on && !workOf(ability) && !full.value) works.push(newWork(ability, props.form))
  works.sort((a, b) => order.value.indexOf(a.ability) - order.value.indexOf(b.ability))
  draft.value.works = works
  if (!thenPair(works)) draft.value.then = false
  if (!works.some((work) => work.ability === WRITE)) draft.value.schedule = null
}

const labelOf = (ability) =>
  props.form.abilities.find((each) => each.key === ability)?.label ?? ability

const canThen = computed(() => thenPair(draft.value.works) !== null)
const writes = computed(() => draft.value.works.some((work) => work.ability === WRITE))

const schedules = computed(() => [
  { key: '', label: 'When you ask' },
  ...props.form.schedules,
])
const schedule = computed({
  get: () => draft.value.schedule ?? '',
  set: (key) => (draft.value.schedule = key || null),
})

const forms = computed(() => props.form.forms.map(({ key, title }) => ({ key, title })))
const checklists = computed(() =>
  props.form.checklists.map((each) => ({
    key: each.key,
    label: `${each.yours ? 'Yours' : 'Ours'}: ${each.title}`,
  })),
)

/** Another list: its version is pinned again when it is saved (D304). */
function setPlan(work, key) {
  if (work.settings.plan === key) return
  work.settings = { plan: key }
}

function setChecklist(work, key) {
  if (work.settings.checklist === key) return
  work.settings = { checklist: key }
}
</script>

<template>
  <div class="part-body">
    <p class="field-help">
      Tick one to three. Each is a kind of work we built and tested once.
    </p>
    <ul
      class="abilities"
      :aria-label="`Kinds of work, at most ${most}`"
    >
      <li
        v-for="ability in form.abilities"
        :key="ability.key"
        class="ability"
        :class="{ on: workOf(ability.key) }"
        :data-ability="ability.key"
      >
        <div class="check-field">
          <Checkbox
            :model-value="Boolean(workOf(ability.key))"
            :input-id="`${id}-${ability.key}`"
            :disabled="!workOf(ability.key) && full"
            binary
            @update:model-value="toggle(ability.key, $event)"
          />
          <label :for="`${id}-${ability.key}`">
            <span>{{ ability.label }}</span>
            <span class="field-help">{{ ability.help }}</span>
            <span
              v-if="ability.tested"
              class="tested"
            >{{ ability.tested }}</span>
          </label>
        </div>
      </li>
    </ul>
    <p
      v-if="full"
      class="muted small"
      role="status"
    >
      {{ most }} kinds of work is the most. Untick one to choose another.
    </p>

    <section
      v-for="(work, index) in draft.works"
      :key="work.uid"
      class="work"
      :aria-label="`Settings of ${labelOf(work.ability)}`"
      :data-work="work.ability"
    >
      <h3>{{ index + 1 }}. {{ labelOf(work.ability) }}</h3>
      <div class="field">
        <label :for="`${id}-title-${work.uid}`">What you call this work</label>
        <InputText
          :id="`${id}-title-${work.uid}`"
          v-model="work.title"
          :maxlength="bounds.work_title ?? 60"
        />
        <p class="field-help">
          The button on its desk says: Ask for: {{ work.title || '...' }}
        </p>
      </div>

      <SortsEditor
        v-if="work.ability === SORT"
        v-model="work.settings.sorts"
        :bounds="bounds"
      />

      <PlanPicker
        v-else-if="work.ability === WRITE"
        :model-value="work.settings.plan"
        :company-id="companyId"
        :plans="form.plans"
        @update:model-value="setPlan(work, $event)"
        @made="$emit('plan-made', $event)"
      />

      <div
        v-else-if="work.ability === FILL"
        class="field"
      >
        <label :for="`${id}-form-${work.uid}`">The form it fills</label>
        <Select
          v-model="work.settings.form"
          :input-id="`${id}-form-${work.uid}`"
          :options="forms"
          option-label="title"
          option-value="key"
          placeholder="Choose a form"
          class="wide"
        />
      </div>

      <div
        v-else-if="work.ability === CHECK"
        class="field"
      >
        <label :for="`${id}-checklist-${work.uid}`">The checklist it checks against</label>
        <Select
          :model-value="work.settings.checklist"
          :input-id="`${id}-checklist-${work.uid}`"
          :options="checklists"
          option-label="label"
          option-value="key"
          placeholder="Choose a checklist"
          class="wide"
          @update:model-value="setChecklist(work, $event)"
        />
        <p class="field-help">
          To change a checklist, make your own copy under Control, This company.
        </p>
      </div>

      <div
        v-else-if="work.ability === ANSWER"
        class="field"
      >
        <label :for="`${id}-longest-${work.uid}`">Longest answer, in words</label>
        <InputNumber
          v-model="work.settings.longest"
          :input-id="`${id}-longest-${work.uid}`"
          :min="bounds.answer_longest?.[0] ?? 40"
          :max="bounds.answer_longest?.[1] ?? 120"
          show-buttons
          class="number"
        />
      </div>
    </section>

    <div
      v-if="canThen"
      class="check-field then"
    >
      <ToggleSwitch
        v-model="draft.then"
        :input-id="`${id}-then`"
      />
      <label :for="`${id}-then`">
        <span>Then write a reply with what it sorted</span>
        <span class="field-help">After each sort, the reply is written at once, with the sort.</span>
      </label>
    </div>

    <div
      v-if="writes"
      class="field"
    >
      <label :for="`${id}-schedule`">When it writes by itself</label>
      <Select
        v-model="schedule"
        :input-id="`${id}-schedule`"
        :options="schedules"
        option-label="label"
        option-value="key"
        class="wide"
      />
      <p class="field-help">
        A schedule writes from its lines only. When you ask, it reads your message too.
      </p>
    </div>
  </div>
</template>

<style scoped>
.part-body {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.abilities {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(15rem, 100%), 1fr));
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.ability {
  padding: 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
}

.ability.on {
  border-color: var(--p-primary-color);
  background: var(--p-primary-50);
}

.tested {
  color: var(--p-primary-700);
  font-size: 0.8125rem;
  font-weight: 600;
}

.work {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 0.875rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
}

.work h3 {
  margin: 0;
}

.wide {
  width: 100%;
}

.number {
  max-width: 10rem;
}

.then {
  padding: 0.75rem;
  border-radius: 10px;
  background: var(--p-surface-50);
}

.small {
  font-size: 0.875rem;
}
</style>
