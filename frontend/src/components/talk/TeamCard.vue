<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, useId } from 'vue'

import { addTeam } from '@/api/posts.js'
import { useOrgStore } from '@/stores/org.js'

/**
 * Posts that the CEO proposes for a goal (sprint 25). Nothing is added by looking: only
 * "Add these" does it, for the ticked rows, and pressing it twice adds them once.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  card: { type: Object, required: true },
})
const emit = defineEmits(['discard'])

const id = useId()
const org = useOrgStore()
const departments = computed(() => org.graph?.departments ?? [])

// The department that the words of the job point to: an existing one, or a fixed one to add
const suggestedChoice = (row) => row.department?.id ?? (row.department ? `new:${row.department.key}` : '')
const rows = ref(
  props.card.rows.map((row) => ({ ...row, ticked: true, departmentId: suggestedChoice(row) })),
)
const added = ref(props.card.added ?? [])
const saving = ref(false)
const error = ref('')
const ticked = computed(() => rows.value.filter((row) => row.ticked))
// A person always has a department: "Add these" waits until each free row has one
const needsChoice = computed(() => ticked.value.some((row) => !row.key && !row.departmentId))

async function save() {
  if (saving.value || !ticked.value.length) return
  saving.value = true
  error.value = ''
  try {
    const result = await addTeam(props.companyId, {
      group_id: props.card.group_id,
      rows: ticked.value.map((row) => ({
        key: row.key,
        kind: row.kind,
        title: row.title,
        // An AI employee keeps the name of its post; a person can be renamed later
        name: row.kind === 'ai' ? '' : row.name,
        department_id: row.key || row.departmentId.startsWith('new:') ? null : row.departmentId || null,
        department_key: row.departmentId.startsWith('new:') ? row.departmentId.slice(4) : null,
      })),
    })
    added.value = result.added
    org.load(props.companyId, { force: true })
  } catch (e) {
    error.value = e.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section
    class="card"
    aria-label="Team to add"
  >
    <p
      v-if="added.length"
      role="status"
    >
      Added: {{ added.map((member) => member.name).join(', ') }}. You find them under Control, Team.
    </p>
    <template v-else>
      <ul class="rows">
        <li
          v-for="(row, at) in rows"
          :key="row.key ?? row.title"
          class="row"
        >
          <label class="pick">
            <input
              v-model="row.ticked"
              type="checkbox"
            >
            <span>
              <strong>{{ row.title }}</strong>
              <span class="muted tag">{{ row.kind === 'ai' ? 'AI employee' : 'A person' }}</span>
            </span>
          </label>
          <p
            v-if="row.does"
            class="muted"
          >
            {{ row.does }}
          </p>
          <p
            v-if="row.kind === 'ai'"
            class="muted"
          >
            {{ row.credits_a_month ? `About ${row.credits_a_month} credits a month, plus what you ask for.` : 'Costs only what you ask for.' }}
          </p>
          <div
            v-if="row.ticked && row.key && !row.person_only"
            class="kind"
          >
            <label :for="`${id}-kind-${at}`">Who does it</label>
            <select
              :id="`${id}-kind-${at}`"
              v-model="row.kind"
            >
              <option value="ai">
                AI employee
              </option>
              <option value="person">
                A person
              </option>
            </select>
          </div>
          <div
            v-if="row.ticked && !row.key"
            class="kind"
          >
            <label :for="`${id}-department-${at}`">Department</label>
            <select
              :id="`${id}-department-${at}`"
              v-model="row.departmentId"
            >
              <option value="">
                Choose a department
              </option>
              <option
                v-if="row.department && !row.department.id"
                :value="`new:${row.department.key}`"
              >
                {{ row.department.name }} (new)
              </option>
              <option
                v-for="department in departments"
                :key="department.id"
                :value="department.id"
              >
                {{ department.name }}
              </option>
            </select>
          </div>
        </li>
      </ul>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="button"
          label="Add these"
          :disabled="!ticked.length || needsChoice"
          :loading="saving"
          @click="save"
        />
        <Button
          type="button"
          label="Not right"
          severity="secondary"
          text
          :disabled="saving"
          @click="emit('discard')"
        />
      </div>
    </template>
  </section>
</template>

<style scoped>
.card,
.rows {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.rows {
  margin: 0;
  padding: 0;
  list-style: none;
}
.row {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--p-surface-200);
}
.row p {
  margin: 0;
  font-size: 0.875rem;
}
.pick {
  display: flex;
  gap: 0.5rem;
  align-items: baseline;
  min-height: 2rem;
}
.tag {
  margin-left: 0.5rem;
  font-size: 0.8125rem;
}
.kind {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}
.buttons {
  display: flex;
  gap: 0.5rem;
}
</style>
