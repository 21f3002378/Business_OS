<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, ref, useId } from 'vue'

import AiQuestion from '@/components/builder/AiQuestion.vue'
import MemberKindTag from '@/components/common/MemberKindTag.vue'
import { useRemembered } from '@/composables/useRemembered.js'
import { previewOf, startEdit, toCreate } from '@/lib/proposal.js'

/** The proposed company. The owner changes it here, and then creates it. */

const props = defineProps({
  plan: {
    type: /** @type {import('vue').PropType<import('@/api/builder.js').Plan>} */ (Object),
    required: true,
  },
  sending: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['create'])

const MOST_PEOPLE = 20

const id = useId()
const proposal = computed(() => props.plan.proposal)
const proposed = JSON.stringify(props.plan.proposal)
// Changes are there again after a reload, unless other answers led to another proposal
const { value: remembered, forget } = useRemembered(
  `proposal.${props.plan.company_id}`,
  () => ({ proposed, edit: startEdit(props.plan.proposal) }),
  (old) => old.proposed === proposed,
)
const edit = computed(() => {
  const old = remembered.value.edit
  // Changes remembered before the team could be chosen
  old.posts ??= {}
  old.post_people ??= {}
  old.ai_reads ??= null
  return old
})
// A yes given at the start is not asked again (S30-02)
const askAi = computed(
  () => props.plan.ai_question && props.plan.ai_terms && !props.plan.ai_may_read,
)
const HOLDERS = [
  { value: 'ai', label: 'AI employee' },
  { value: 'person', label: 'A person' },
  { value: 'none', label: 'Not now' },
]
const preview = computed(() => previewOf(proposal.value, edit.value))
const missing = ref('')

const fitting = computed(() => proposal.value.departments.filter((each) => each.included))
const others = computed(() => proposal.value.departments.filter((each) => !each.included))
const places = computed(() => [
  { label: 'No department', value: null },
  ...proposal.value.departments
    .filter((each) => edit.value.departments.includes(each.key))
    .map((each) => ({ label: each.name, value: each.key })),
])
/** @param {import('@/api/builder.js').Person} person */
const placeOf = (person) =>
  edit.value.departments.includes(person.department ?? '') ? person.department : null

function addPerson() {
  edit.value.people.push({ name: '', job: '', department: null })
}

function create() {
  if (props.sending) return
  missing.value = ''
  if (!edit.value.company_name.trim()) missing.value = 'Give your company a name.'
  else if (askAi.value && edit.value.ai_reads === null)
    missing.value = 'Say whether the AI may read this company.'
  else if (edit.value.people.some((person) => !person.job.trim()))
    missing.value = 'Write for each person what they do, or remove the line.'
  if (missing.value) return
  emit('create', toCreate(proposal.value, edit.value), forget)
}
</script>

<template>
  <form
    class="proposal"
    novalidate
    @submit.prevent="create"
  >
    <p v-if="proposal.planned">
      You have not started yet, so this is a plan: who you will need, and for what. You can try it out
      with made-up records.
    </p>
    <div class="field">
      <label :for="`${id}-name`">Name of the company</label>
      <InputText
        :id="`${id}-name`"
        v-model="edit.company_name"
        maxlength="120"
        autocomplete="organization"
        placeholder="For example: Meera’s Pottery"
        fluid
      />
    </div>

    <section class="section">
      <h2>What you do</h2>
      <ul class="plain">
        <li
          v-for="line in proposal.lines"
          :key="line.key"
        >
          {{ line.label }}
        </li>
      </ul>
    </section>

    <section class="section">
      <h2>Departments</h2>
      <p class="muted">
        Take away what you do not need.
      </p>
      <div class="panel list">
        <div
          v-for="department in fitting"
          :key="department.key"
          class="check-field row"
        >
          <Checkbox
            v-model="edit.departments"
            :input-id="`${id}-${department.key}`"
            :value="department.key"
            :disabled="department.always"
          />
          <label :for="`${id}-${department.key}`">
            {{ department.name }}
            <span class="field-help">
              {{ department.quoted ? `You wrote: “${department.reason}”` : department.reason }}
              {{ department.always ? 'Every company has it.' : '' }}
            </span>
          </label>
        </div>
      </div>
      <details v-if="others.length">
        <summary>Add a department</summary>
        <div class="panel list">
          <div
            v-for="department in others"
            :key="department.key"
            class="check-field row"
          >
            <Checkbox
              v-model="edit.departments"
              :input-id="`${id}-${department.key}`"
              :value="department.key"
            />
            <label :for="`${id}-${department.key}`">
              {{ department.name }}
              <span class="field-help">{{ department.reason }}</span>
            </label>
          </div>
        </div>
      </details>
      <div aria-live="polite">
        <Message
          v-for="each in preview.consequences"
          :key="each.key"
          severity="warn"
        >
          Without {{ each.name }}: {{ each.text }}
        </Message>
      </div>
    </section>

    <section class="section">
      <h2>Your team</h2>
      <p class="muted">
        Choose for each post: an AI employee, a person you have, or nobody for now. You can change it
        later under Control, Team.
      </p>
      <div class="panel list">
        <div
          v-for="member in preview.posts"
          :key="member.key"
          class="row"
        >
          <div class="person">
            <MemberKindTag :kind="member.holder === 'ai' ? 'ai' : 'human'" />
            <strong>{{ member.title }}</strong>
            <span
              v-if="member.must"
              class="muted"
            >Always there</span>
          </div>
          <div
            v-if="member.holder === 'ai'"
            class="person"
          >
            <InputText
              v-model="edit.names[member.key]"
              :aria-label="`Name of the ${member.title}`"
              maxlength="60"
              size="small"
            />
          </div>
          <div
            v-else-if="member.holder === 'person'"
            class="person"
          >
            <InputText
              v-model="edit.post_people[member.key]"
              :aria-label="`Name of the person who is your ${member.title}`"
              placeholder="Name"
              maxlength="120"
              size="small"
            />
          </div>
          <small class="field-help">{{ member.work.join(', ') }}</small>
          <div
            v-if="!member.must"
            class="person holders"
            role="group"
            :aria-label="`Who is your ${member.title}`"
          >
            <Button
              v-for="holder in HOLDERS.filter((each) => !member.person_only || each.value !== 'ai')"
              :key="holder.value"
              type="button"
              :label="holder.label"
              size="small"
              :severity="member.holder === holder.value ? 'primary' : 'secondary'"
              :outlined="member.holder !== holder.value"
              :aria-pressed="member.holder === holder.value"
              @click="edit.posts[member.key] = holder.value"
            />
          </div>
          <small
            v-if="member.holder !== 'ai' && member.stops_without?.length"
            class="field-help"
          >
            Without an AI employee here, this waits: {{ member.stops_without?.join(', ') }}.
          </small>
        </div>
      </div>
      <p
        v-for="member in preview.notCreated"
        :key="member.key"
        class="muted"
      >
        No {{ member.title }}: this job needs departments that you took away.
      </p>
      <p
        v-if="preview.withoutAi.length"
        class="muted"
      >
        No AI employee can do this work yet:
        {{ preview.withoutAi.map((each) => each.name).join(', ') }}. You or your people lead it.
      </p>
    </section>

    <section class="section">
      <h2>People who work with you</h2>
      <p class="muted">
        Names are not needed now.
      </p>
      <div
        v-if="edit.people.length"
        class="panel list"
      >
        <div
          v-for="(person, index) in edit.people"
          :key="index"
          class="row person"
        >
          <InputText
            v-model="person.name"
            :aria-label="`Name of person ${index + 1}`"
            placeholder="Name"
            maxlength="120"
            size="small"
          />
          <InputText
            v-model="person.job"
            :aria-label="`What person ${index + 1} does`"
            placeholder="What do they do?"
            maxlength="120"
            size="small"
          />
          <Select
            :model-value="placeOf(person)"
            :options="places"
            option-label="label"
            option-value="value"
            placeholder="No department"
            class="place"
            :aria-label="`Department of person ${index + 1}`"
            size="small"
            @update:model-value="person.department = $event"
          />
          <Button
            type="button"
            label="Remove"
            severity="secondary"
            text
            size="small"
            :aria-label="`Remove ${person.name || person.job || `person ${index + 1}`}`"
            @click="edit.people.splice(index, 1)"
          />
        </div>
      </div>
      <div>
        <Button
          v-if="edit.people.length < MOST_PEOPLE"
          type="button"
          label="Add a person"
          severity="secondary"
          outlined
          size="small"
          @click="addPerson"
        />
      </div>
    </section>

    <section
      v-if="preview.limits.length"
      class="section"
    >
      <h2>What no AI employee may ever do here</h2>
      <p class="muted">
        These limits always hold, also for employees you hire later.
      </p>
      <div class="panel list">
        <div
          v-for="limit in preview.limits"
          :key="limit.key"
          class="row"
        >
          <strong>{{ limit.title }}</strong>
          <span>{{ limit.text }}</span>
        </div>
      </div>
    </section>

    <p
      v-if="proposal.outside.length"
      class="muted"
    >
      You also use {{ proposal.outside.join(', ') }}. BusinessOS cannot work with these yet, so this
      part stays with you.
    </p>

    <p
      v-if="plan.ai_question && plan.ai_may_read"
      class="muted"
    >
      The AI may read this company. You can change this under Control, This company.
    </p>
    <AiQuestion
      v-if="askAi"
      v-model="edit.ai_reads"
      :terms="plan.ai_terms"
    />

    <Message
      v-if="missing || error"
      severity="error"
    >
      {{ missing || error }}
    </Message>
    <div class="buttons">
      <Button
        type="submit"
        label="Create my company"
        :loading="sending"
      />
      <slot />
    </div>
  </form>
</template>

<style scoped>
.proposal {
  display: flex;
  flex-direction: column;
  gap: 2rem;
  overflow-wrap: anywhere;
}

.plain {
  margin: 0;
  padding-left: 1.25rem;
}

.list {
  padding: 0 1rem;
}

.row {
  padding: 0.75rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.row:first-child {
  border-top: 0;
}

.row > small,
.row > strong,
.row > span {
  display: block;
}

.row > small {
  margin-top: 0.25rem;
}

.person {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.person > input {
  flex: 1 1 10rem;
  max-width: 16rem;
  min-width: 0;
}

.place {
  flex: 0 1 12rem;
  min-width: 0;
}

details {
  margin-top: 0.25rem;
}

details .panel {
  margin-top: 0.5rem;
}

summary {
  color: var(--p-primary-color);
  font-weight: 500;
  cursor: pointer;
}
</style>
