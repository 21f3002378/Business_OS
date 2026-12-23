<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, useId, watch } from 'vue'

import ChecklistEditor from '@/components/control/ChecklistEditor.vue'
import StepListEditor from '@/components/control/StepListEditor.vue'
import TextPlanEditor from '@/components/control/TextPlanEditor.vue'
import HistoryPanel from '@/components/versions/HistoryPanel.vue'
import { useOwnListsStore } from '@/stores/definitions.js'

/**
 * **Your checklists and texts** on Control → This company (S47-10, D304): each step list,
 * checklist and text plan the company uses. **Make your own copy**, change it within what the
 * app allows, and each **Save** is a version with its history and **Go back**. Owner only.
 */

const props = defineProps({ companyId: { type: String, required: true } })

const EDITORS = { steps: StepListEditor, checklist: ChecklistEditor, text: TextPlanEditor }

const lists = useOwnListsStore()
const id = useId()

watch(
  () => props.companyId,
  (companyId) => lists.load(companyId),
  { immediate: true },
)

/** "checklist/video_hand_in" of the row that is open */
const openRow = ref('')
const opening = ref(false)
const busy = ref(false)
const problem = ref('')
const note = ref('')
const reloads = ref(0)

const rowKey = (each) => `${each.kind}/${each.key}`
const open = computed(() => {
  const one = lists.open
  return one && rowKey(one) === openRow.value ? one : null
})

async function choose(each) {
  problem.value = ''
  note.value = ''
  if (openRow.value === rowKey(each)) {
    openRow.value = ''
    lists.close()
    return
  }
  openRow.value = rowKey(each)
  opening.value = true
  try {
    await lists.openList(each.kind, each.key)
  } catch (e) {
    problem.value = e.message
  } finally {
    opening.value = false
  }
}

async function run(work, done) {
  if (busy.value) return
  busy.value = true
  problem.value = ''
  note.value = ''
  try {
    const one = await work()
    openRow.value = rowKey(one)
    note.value = done(one)
    reloads.value += 1
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = false
  }
}

const copy = (one) =>
  run(
    () => lists.copy(one.kind, one.key),
    (kept) => `Your own copy is version ${kept.version}. Change it below.`,
  )

const save = (one, values) =>
  run(
    () => lists.change(one.kind, one.key, values),
    (kept) => `Saved as version ${kept.version}.`,
  )

async function wentBack() {
  note.value = ''
  try {
    await lists.reloadOpen()
  } catch (e) {
    problem.value = e.message
  }
}

// --- A text plan of your own -----------------------------------------------------------------

const making = ref(false)
const planTitle = ref('')

function makePlan() {
  const title = planTitle.value.trim()
  if (!title) return
  run(
    () => lists.newPlan(title),
    (kept) => {
      making.value = false
      planTitle.value = ''
      return `${kept.title} is made. Write what it is for below.`
    },
  )
}

const retry = () => lists.load(props.companyId)
</script>

<template>
  <section
    class="panel own-lists"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      Your checklists and texts
    </h2>
    <p class="muted">
      The step lists, checklists and text plans your employees use. Make your own copy and
      change it: each Save is a new version, and you can go back.
    </p>

    <Message
      v-if="lists.error && !lists.lists"
      severity="error"
    >
      {{ lists.error.message }}
      <Button
        label="Try again"
        link
        size="small"
        @click="retry"
      />
    </Message>
    <p
      v-else-if="!lists.lists"
      class="muted"
    >
      Loading...
    </p>
    <template v-else>
      <p
        v-if="!lists.lists.length"
        class="muted"
      >
        No employee here uses a list yet.
      </p>
      <ul class="rows">
        <li
          v-for="each in lists.lists"
          :key="rowKey(each)"
          :class="{ opened: openRow === rowKey(each) }"
        >
          <div class="row">
            <div class="about">
              <small class="muted">{{ each.kind_label }}</small>
              <strong data-own-words>{{ each.title }}</strong>
              <small
                v-if="each.used_by.length"
                class="muted"
              >Used by: {{ each.used_by.join(', ') }}</small>
            </div>
            <div class="right">
              <Tag
                :value="each.label"
                :severity="each.yours && !each.as_it_came ? 'success' : 'secondary'"
              />
              <Button
                :label="openRow === rowKey(each) ? 'Close' : 'Open'"
                severity="secondary"
                outlined
                size="small"
                :aria-expanded="openRow === rowKey(each)"
                @click="choose(each)"
              />
            </div>
          </div>

          <div
            v-if="openRow === rowKey(each)"
            class="open"
          >
            <p
              v-if="note"
              role="status"
              class="note"
            >
              {{ note }}
            </p>
            <Message
              v-if="problem"
              severity="error"
            >
              {{ problem }}
            </Message>
            <p
              v-if="opening || (!open && !problem)"
              class="muted"
            >
              Loading...
            </p>
            <template v-else-if="open && !open.yours">
              <p class="muted">
                This is the list as it came with the app. Make your own copy to change it.
              </p>
              <div class="buttons">
                <Button
                  label="Make your own copy"
                  :loading="busy"
                  @click="copy(open)"
                />
              </div>
            </template>
            <template v-else-if="open">
              <component
                :is="EDITORS[open.kind]"
                :list="open"
                :saving="busy"
                @save="(values) => save(open, values)"
              />
              <HistoryPanel
                :company-id="companyId"
                :kind="open.kind"
                :item-key="open.key"
                :reload-key="reloads"
                @went-back="wentBack"
              />
            </template>
          </div>
        </li>
      </ul>

      <div
        v-if="making"
        class="new-plan"
      >
        <label
          :for="`${id}-plan`"
          class="field-label"
        >The name of your text plan</label>
        <div class="buttons">
          <InputText
            :id="`${id}-plan`"
            v-model="planTitle"
            maxlength="60"
            @keydown.enter.prevent="makePlan"
          />
          <Button
            label="Make it"
            size="small"
            :loading="busy"
            :disabled="!planTitle.trim()"
            @click="makePlan"
          />
          <Button
            label="Back"
            severity="secondary"
            text
            size="small"
            :disabled="busy"
            @click="making = false"
          />
        </div>
      </div>
      <Button
        v-else
        label="Make your own text plan"
        text
        size="small"
        class="start"
        @click="making = true"
      />
      <Message
        v-if="problem && !openRow"
        severity="error"
      >
        {{ problem }}
      </Message>
    </template>
  </section>
</template>

<style scoped>
.own-lists {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1rem;
}

.rows {
  margin: 0;
  padding: 0;
  list-style: none;
}

.rows > li {
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}

.rows > li:last-child {
  border-bottom: 0;
}

.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
}

.about {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.open {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  margin-top: 0.875rem;
  padding: 1rem;
  border-radius: 8px;
  background: var(--p-surface-50);
}

.note {
  color: var(--p-primary-700);
}

.new-plan {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.field-label {
  font-weight: 500;
}

.start {
  align-self: flex-start;
}
</style>
