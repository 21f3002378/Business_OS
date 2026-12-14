<script setup>
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { askForWork } from '@/api/tasks.js'
import EmployeeSupervision from '@/components/EmployeeSupervision.vue'
import LoadError from '@/components/LoadError.vue'
import MemberKindTag from '@/components/MemberKindTag.vue'
import TaskLine from '@/components/TaskLine.vue'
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

const props = defineProps({
  /** The member to show; null keeps the drawer closed. */
  memberId: { type: String, default: null },
})

const emit = defineEmits(['close'])

const RECENT = 3

const org = useOrgStore()
const session = useSessionStore()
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

const visible = computed({
  get: () => member.value !== null,
  set: (open) => {
    if (!open) emit('close')
  },
})
</script>

<template>
  <Drawer
    v-model:visible="visible"
    position="right"
    :header="member?.display_name ?? 'Employee'"
    :style="{ width: 'min(32rem, 100vw)' }"
  >
    <div
      v-if="member"
      class="profile"
    >
      <p class="profile-role">
        <span>{{ member.title }}</span>
        <MemberKindTag :kind="member.kind" />
      </p>

      <dl class="profile-facts">
        <dt>Department</dt>
        <dd>{{ department?.name ?? 'None' }}</dd>
        <dt>Reports to</dt>
        <dd>{{ manager?.display_name ?? 'You, the owner' }}</dd>
        <dt>Status</dt>
        <dd>{{ memberStatusLabel(member.status) }}</dd>
      </dl>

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
      <section
        v-else-if="!job.can_work"
        class="profile-section"
      >
        <h3>What I do</h3>
        <p
          v-if="member.kind === 'human'"
          class="muted"
        >
          {{ member.display_name }} is a person, so BusinessOS does not do this work.
        </p>
        <p
          v-else
          class="muted"
        >
          {{ member.display_name }} cannot work yet. The AI employees get their jobs one after
          another.
        </p>
      </section>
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
            :label="button.busy ? 'Working on it' : button.label"
            :loading="button.busy"
            size="small"
            @click="ask(button.type)"
          />
        </div>
        <Message
          v-if="asked && !askError"
          severity="info"
        >
          This takes about half a minute. Then you find the answer, and any question for you, on the
          page <RouterLink :to="{ path: '/' }">
            Overview
          </RouterLink>.
        </Message>
        <Message
          v-if="askError"
          severity="error"
        >
          {{ askError }}
        </Message>
      </template>
      <EmployeeSupervision
        v-if="job?.can_work && job.supervision"
        :key="member.id"
        class="profile-section"
        :company-id="session.currentCompanyId"
        :member-id="member.id"
        :name="member.display_name"
        :status="job.status"
        :supervision="job.supervision"
        @changed="afterStep"
      />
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
    </div>
  </Drawer>
</template>

<style scoped>
.profile {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.profile-role {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  font-weight: 500;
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
