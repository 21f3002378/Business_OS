<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { askForWork } from '@/api/tasks.js'
import { useCreditsStore } from '@/stores/credits.js'
import EmployeeSupervision from '@/components/office/EmployeeSupervision.vue'
import JobCardEditor from '@/components/office/JobCardEditor.vue'
import LoadError from '@/components/common/LoadError.vue'
import MemberKindTag from '@/components/common/MemberKindTag.vue'
import ModelLevel from '@/components/office/ModelLevel.vue'
import TaskLine from '@/components/home/TaskLine.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useSelectedMember } from '@/composables/useSelectedMember.js'
import { formatMoment } from '@/lib/format.js'
import { memberStatusLabel } from '@/lib/labels.js'
import { isMoving, pollDelay } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'
import { useProfileStore } from '@/stores/profile.js'
import { useSessionStore } from '@/stores/session.js'
import { useMemberTasksStore } from '@/stores/tasks.js'

/** One employee, in two parts: their work, and their job with its rules. */

const props = defineProps({
  memberId: { type: String, required: true },
})

const emit = defineEmits(['close'])

const RECENT = 5

const org = useOrgStore()
const session = useSessionStore()
const credits = useCreditsStore()
const profile = useProfileStore()
const tasks = useMemberTasksStore()
const { openTask } = useOpenTask()
const { openMember } = useSelectedMember()

const member = computed(() => (props.memberId ? (org.membersById.get(props.memberId) ?? null) : null))
const department = computed(() =>
  member.value?.department_id ? (org.departmentsById.get(member.value.department_id) ?? null) : null,
)
const manager = computed(() =>
  member.value?.reports_to_id ? (org.membersById.get(member.value.reports_to_id) ?? null) : null,
)

const loadProfile = () => profile.load(session.currentCompanyId, props.memberId)
const loadTasks = () => tasks.load(session.currentCompanyId, { memberId: props.memberId })

const askError = ref('')
/** Something was asked for here: say where the answer comes. */
const asked = ref(false)
/** The type of work that was just asked for, until the server has answered. */
const asking = ref(null)

watch(
  () => member.value?.id,
  (id, before) => {
    askError.value = ''
    asked.value = false
    // Somebody who was let go is not in the team any more
    if (!id && before && props.memberId) emit('close')
    if (!id) return
    loadProfile()
    loadTasks()
  },
  { immediate: true },
)
useFollowing(
  loadTasks,
  () => pollDelay(tasks.items ?? []),
  () => Boolean(member.value),
)

const job = computed(() => (profile.data?.member_id === props.memberId ? profile.data : null))
const buttons = computed(() =>
  (job.value?.requests ?? []).map((request) => ({
    type: request.key,
    label: request.button,
    busy:
      asking.value === request.key ||
      (tasks.items ?? []).some((task) => task.type === request.key && isMoving(task)),
  })),
)
/** Whom to ask instead; null for somebody the owner can ask. */
const contact = computed(() =>
  job.value && job.value.contact_id !== props.memberId
    ? (org.membersById.get(job.value.contact_id) ?? null)
    : null,
)

/** @param {string} type */
async function ask(type) {
  asking.value = type
  askError.value = ''
  try {
    const task = await askForWork(session.currentCompanyId, { memberId: props.memberId, type })
    asked.value = true
    // Passed on to a colleague, so it is not in the list below
    if (task.member_id !== props.memberId) openTask(task.id)
  } catch (error) {
    askError.value = error.message
  }
  await loadTasks()
  asking.value = null
}

function afterStep() {
  loadProfile()
  loadTasks()
}

/** @type {import('vue').Ref<'work' | 'job'>} */
const part = ref('work')
watch(
  () => props.memberId,
  () => (part.value = 'work'),
)
</script>

<template>
  <div
    v-if="member"
    class="profile"
  >
    <p class="profile-role">
      <span>{{ member.title }}</span>
      <MemberKindTag :kind="member.kind" />
      <span class="muted">{{ memberStatusLabel(member.status) }}</span>
    </p>
    <RouterLink
      v-if="member.may_open_desk !== false"
      :to="`/office/employee/${member.id}`"
      class="link-button"
    >
      Open the desk
    </RouterLink>

    <LoadError
      v-if="profile.error"
      :message="profile.error.message"
      @retry="loadProfile"
    />
    <p
      v-else-if="!job"
      class="muted"
    >
      Loading the job...
    </p>

    <div
      class="parts"
      role="group"
      aria-label="Work or job"
    >
      <button
        type="button"
        :aria-pressed="part === 'work'"
        @click="part = 'work'"
      >
        Work
      </button>
      <button
        type="button"
        :aria-pressed="part === 'job'"
        @click="part = 'job'"
      >
        Job
      </button>
    </div>

    <!-- Both stay in the page, so that nothing is loaded again when the part changes -->
    <div
      v-show="part === 'work'"
      class="part"
      data-part="work"
    >
      <template v-if="job && (job.can_work || buttons.length)">
        <p
          v-if="session.isOwner && contact"
          class="muted"
        >
          {{ member.display_name }} gets work from {{ contact.display_name }}.
          <button
            type="button"
            class="link-button"
            @click="openMember(contact.id)"
          >
            Ask {{ contact.display_name }}
          </button>
        </p>
        <div
          v-if="session.isOwner && buttons.length"
          class="profile-actions"
        >
          <Button
            v-for="button in buttons"
            :key="button.type"
            :label="(button.busy ? 'Working on it' : button.label) + credits.priceWords(button.type)"
            :loading="button.busy"
            size="small"
            @click="ask(button.type)"
          />
        </div>
        <Message
          v-if="asked && !askError"
          severity="info"
        >
          This takes about half a minute. Then you find the answer, and any question for you, on
          <RouterLink :to="{ name: 'home' }">
            Home
          </RouterLink>.
        </Message>
        <Message
          v-if="askError"
          severity="error"
        >
          {{ askError }}
        </Message>
      </template>
      <template v-if="job?.can_work">
        <section class="profile-section">
          <h3>Recent work</h3>
          <LoadError
            v-if="tasks.error"
            :message="tasks.error.message"
            @retry="loadTasks"
          />
          <p
            v-else-if="tasks.items && !tasks.items.length"
            class="muted"
          >
            Nothing yet.
          </p>
          <ul
            v-if="tasks.items?.length"
            class="work"
          >
            <TaskLine
              v-for="task in tasks.items.slice(0, RECENT)"
              :key="task.id"
              :task="task"
              @open="openTask"
            />
          </ul>
        </section>
        <section
          v-if="job.works_when.length"
          class="profile-section"
        >
          <h3>When I work</h3>
          <ul>
            <li
              v-for="when in job.works_when"
              :key="when.label"
            >
              {{ when.label }}
              <small
                v-if="when.next_run_at"
                class="muted"
              >(next: {{ formatMoment(when.next_run_at) }})</small>
            </li>
          </ul>
        </section>
      </template>
      <p
        v-else-if="job"
        class="muted"
      >
        <template v-if="member.kind === 'human'">
          {{ member.display_name }} is a person, so BusinessOS does not do this work.
        </template>
        <template v-else>
          {{ member.display_name }} cannot work yet. The AI employees get their jobs one after
          another.
        </template>
      </p>
    </div>

    <div
      v-show="part === 'job'"
      class="part"
      data-part="job"
    >
      <dl class="profile-facts">
        <dt>Department</dt>
        <dd>{{ department?.name ?? 'None' }}</dd>
        <dt>Reports to</dt>
        <dd>{{ manager?.display_name ?? 'You, the owner' }}</dd>
      </dl>
      <template v-if="job?.can_work">
        <section class="profile-section">
          <h3>What I do</h3>
          <p>{{ job.mission }}</p>
          <ul>
            <li
              v-for="line in job.responsibilities"
              :key="line"
            >
              {{ line }}
            </li>
          </ul>
        </section>
        <section
          v-if="job.may_use.length"
          class="profile-section"
        >
          <h3>What I may do</h3>
          <ul>
            <li
              v-for="line in job.may_use"
              :key="line"
            >
              {{ line }}
            </li>
          </ul>
        </section>
        <EmployeeSupervision
          v-if="job.supervision"
          :key="member.id"
          class="profile-section"
          :company-id="session.currentCompanyId"
          :member-id="member.id"
          :name="member.display_name"
          :status="job.status"
          :supervision="job.supervision"
          @changed="afterStep"
        />
        <ModelLevel
          v-if="session.isOwner && member.kind === 'ai'"
          :key="`level-${member.id}`"
          :company-id="session.currentCompanyId"
          :member-id="member.id"
          class="profile-section"
        />
        <JobCardEditor
          v-if="session.isOwner && member.kind === 'ai'"
          :key="`card-${member.id}`"
          :company-id="session.currentCompanyId"
          :member-id="member.id"
          class="profile-section"
          @changed="afterStep"
        />
        <section
          v-if="job.out_of_scope.length"
          class="profile-section"
        >
          <h3>What I do not do</h3>
          <ul>
            <li
              v-for="line in job.out_of_scope"
              :key="line"
            >
              {{ line }}
            </li>
          </ul>
        </section>
      </template>
    </div>
  </div>
</template>

<style scoped>
.profile {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.profile-role {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  font-weight: 500;
}

.parts {
  display: flex;
  border-bottom: 1px solid var(--p-content-border-color);
}

.parts button {
  padding: 0.5rem 1rem;
  border: 0;
  border-bottom: 3px solid transparent;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.parts button[aria-pressed='true'] {
  border-color: var(--p-primary-color);
  color: var(--p-primary-700);
}

.part {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.profile-facts {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.5rem 1rem;
  margin: 0;
}

.profile-facts dt {
  color: var(--p-text-muted-color);
}

.profile-facts dd {
  margin: 0;
}

.profile-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.profile-section {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}

.profile-section ul {
  margin: 0;
  padding-left: 1.25rem;
}

.profile-section .work {
  padding: 0;
  list-style: none;
}
</style>
