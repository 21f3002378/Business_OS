<script setup>
import SkillPacks from '@/components/people/SkillPacks.vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref } from 'vue'

import { addPeople } from '@/api/people.js'
import { useOrgStore } from '@/stores/org.js'

/**
 * People that the CEO read out of a sentence, to check before anybody is added (sprint 14).
 * Every field can be changed. Nothing is added by looking: only "Add" does it, and pressing
 * it twice adds the people once (the same group number is sent).
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** @type {import('vue').PropType<{ group_id: string, department_id: string | null, rows: { title: string, name: string, skills: string[], problems: string[], notes: string[] }[], too_many: boolean, ready: boolean }>} */
  card: { type: Object, required: true },
})
const emit = defineEmits(['saved', 'discard'])

const org = useOrgStore()
const departments = computed(() => org.graph?.departments ?? [])

const rows = ref(
  props.card.rows.map((row) => ({ ...row, skills: row.skills.join(', ') })),
)
const departmentId = ref(props.card.department_id ?? '')
const already = props.card.added?.length ? props.card.added : null
const state = ref(already ? 'saved' : 'looking') // looking | saving | saved
const error = ref('')
const added = ref(already ?? [])

const ready = computed(() => rows.value.length > 0 && rows.value.every((row) => row.title.trim()))
const label = computed(() => `Add ${rows.value.length} ${rows.value.length === 1 ? 'person' : 'people'}`)

function drop(at) {
  rows.value = rows.value.filter((_, place) => place !== at)
}

async function save() {
  if (state.value === 'saving' || !ready.value) return
  state.value = 'saving'
  error.value = ''
  try {
    const result = await addPeople(props.companyId, {
      group_id: props.card.group_id,
      department_id: departmentId.value || null,
      people: rows.value.map((row) => ({
        title: row.title.trim(),
        name: row.name.trim(),
        skills: row.skills
          .split(',')
          .map((skill) => skill.trim())
          .filter(Boolean),
      })),
    })
    added.value = result.people
    state.value = 'saved'
    org.load(props.companyId, { force: true })
    emit('saved', result.people)
  } catch (e) {
    error.value = e.message
    state.value = 'looking'
  }
}
</script>

<template>
  <section
    class="card"
    aria-label="People to add"
  >
    <template v-if="state !== 'saved'">
      <ul class="rows">
        <li
          v-for="(row, at) in rows"
          :key="at"
          class="row"
        >
          <label :for="`pc-title-${at}`">Job</label>
          <input
            :id="`pc-title-${at}`"
            v-model="row.title"
            maxlength="120"
            autocomplete="off"
          >
          <label :for="`pc-name-${at}`">Name (empty: the job)</label>
          <input
            :id="`pc-name-${at}`"
            v-model="row.name"
            maxlength="120"
            autocomplete="off"
          >
          <SkillPacks
            :title="row.title"
            @pick="row.skills = $event.join(', ')"
          />
          <label :for="`pc-skills-${at}`">Skills (with commas)</label>
          <input
            :id="`pc-skills-${at}`"
            v-model="row.skills"
            autocomplete="off"
          >
          <p
            v-for="note in row.notes"
            :key="note"
            class="muted"
          >
            {{ note }}
          </p>
          <p
            v-for="problem in row.problems"
            :key="problem"
            class="problem"
          >
            {{ problem }}
          </p>
          <button
            type="button"
            class="link-button"
            @click="drop(at)"
          >
            Leave out
          </button>
        </li>
      </ul>
      <div
        v-if="departments.length"
        class="where"
      >
        <label for="pc-department">Department</label>
        <select
          id="pc-department"
          v-model="departmentId"
        >
          <option value="">
            None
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
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="button"
          :label="label"
          :disabled="!ready"
          :loading="state === 'saving'"
          @click="save"
        />
        <Button
          type="button"
          label="Not right"
          severity="secondary"
          text
          :disabled="state === 'saving'"
          @click="emit('discard')"
        />
      </div>
    </template>
    <p
      v-else
      role="status"
    >
      Added: {{ added.map((person) => person.name).join(', ') }}. You find them under Control, This company.
    </p>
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

.problem {
  color: var(--p-red-600);
}

.where {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.buttons {
  display: flex;
  gap: 0.5rem;
}
</style>
