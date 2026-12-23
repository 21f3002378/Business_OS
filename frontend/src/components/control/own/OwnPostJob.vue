<script setup>
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import { computed, useId } from 'vue'

import LineList from './LineList.vue'

/**
 * **The job** of an own post (S47-09): its title, its department (the fixed list, D60), one line
 * of what it does, and its own "never" lines. Who it reports to is worked out by code (D157) and
 * only shown here; the owner never chooses it.
 *
 * Props: `form` (the server's form: departments and bounds), `reportsTo` ({name, title} or
 * null). v-model: the draft (`title`, `department`, `does`, `never`, `credits_a_month`).
 */

const draft = defineModel({ type: Object, required: true })
const props = defineProps({
  form: { type: Object, required: true },
  reportsTo: { type: Object, default: null },
})

const id = useId()
const bounds = computed(() => props.form.bounds ?? {})
const titleBounds = computed(() => bounds.value.title ?? [3, 60])
const departments = computed(() => props.form.departments.map(({ key, name }) => ({ key, name })))

/** The boss code would choose: the open post's, else the department's. */
const boss = computed(() => {
  if (props.reportsTo) return props.reportsTo
  return props.form.departments.find((each) => each.key === draft.value.department)?.reports_to ?? null
})
</script>

<template>
  <div class="part-body">
    <div class="field">
      <label :for="`${id}-title`">Title</label>
      <InputText
        :id="`${id}-title`"
        v-model="draft.title"
        :maxlength="titleBounds[1]"
        placeholder="For example: Instagram reply helper"
      />
    </div>

    <div class="field">
      <label :for="`${id}-department`">Department</label>
      <Select
        v-model="draft.department"
        :input-id="`${id}-department`"
        :options="departments"
        option-label="name"
        option-value="key"
        placeholder="Choose a department"
        class="wide"
      />
      <p
        v-if="boss"
        class="boss"
        data-boss
      >
        {{ `Reports to: ${boss.name} (${boss.title})` }}
      </p>
      <p class="field-help">
        The app chooses who it reports to: the lead of the department, else the CEO.
      </p>
    </div>

    <div class="field">
      <label :for="`${id}-does`">What it does, in one line</label>
      <InputText
        :id="`${id}-does`"
        v-model="draft.does"
        :maxlength="bounds.does ?? 200"
        placeholder="For example: Sorts Instagram messages and writes a reply"
      />
    </div>

    <div class="field">
      <span class="field-label">It never does this</span>
      <p class="field-help">
        Two lines are always there: it sends nothing, and it never promises a price, a discount or a date.
      </p>
      <LineList
        v-model="draft.never"
        label="Never line"
        :most="bounds.never ?? 5"
        :longest="bounds.line ?? 200"
        placeholder="For example: Talk about other shops"
        add-label="Add a never line"
      />
    </div>

    <div class="field">
      <label :for="`${id}-cap`">Credits a month, at most</label>
      <InputNumber
        v-model="draft.credits_a_month"
        :input-id="`${id}-cap`"
        :min="0"
        :max="bounds.credits_a_month ?? 500"
        show-buttons
        class="cap"
      />
      <p class="field-help">
        0 means no cap of its own. Your company's budget always holds.
      </p>
    </div>
  </div>
</template>

<style scoped>
.part-body {
  display: flex;
  flex-direction: column;
  gap: 1.125rem;
}

.field-label {
  font-weight: 500;
}

.wide {
  width: 100%;
}

.boss {
  margin-top: 0.25rem;
}

.cap {
  max-width: 10rem;
}
</style>
