<script setup>
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import ApprovalCard from '@/components/ApprovalCard.vue'
import BriefPanel from '@/components/BriefPanel.vue'
import AddCompany from '@/components/builder/AddCompany.vue'
import FirstStepsCard from '@/components/home/FirstStepsCard.vue'
import InsightsPanel from '@/components/home/InsightsPanel.vue'
import WritePanel from '@/components/home/WritePanel.vue'
import KeyNumbersPanel from '@/components/KeyNumbersPanel.vue'
import TaskLine from '@/components/TaskLine.vue'
import TaskPanel from '@/components/TaskPanel.vue'
import ToldPanel from '@/components/ToldPanel.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { requestWords } from '@/lib/requests.js'
import { isMoving, pollDelay } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'
import { useOverviewStore } from '@/stores/overview.js'
import { useSessionStore } from '@/stores/session.js'
import {
  useNeedsYouStore,
  useOpenTaskStore,
  useTodayStore,
  useToldStore,
  useWaitingApprovalsStore,
} from '@/stores/tasks.js'

/** Team today is a glance; the office shows everybody. */
const TEAM_LINES = 4

const session = useSessionStore()
const org = useOrgStore()
const overview = useOverviewStore()
const today = useTodayStore()
const needsYou = useNeedsYouStore()
const approvals = useWaitingApprovalsStore()
const told = useToldStore()
const shown = useOpenTaskStore()
const { openTask } = useOpenTask()

const loadToday = () => today.load(session.currentCompanyId, { view: 'today' })
/** The requests first, so that a task that waits for an answer is drawn with its card. */
async function loadNeedsYou() {
  const companyId = session.currentCompanyId
  if (session.isOwner) await approvals.load(companyId)
  if (companyId === session.currentCompanyId) await needsYou.load(companyId, { view: 'needs_you' })
}
const requestOf = (task) =>
  (session.isOwner && approvals.data?.find((approval) => approval.task_id === task.id)) || null
const loadTold = () => (session.isOwner ? told.load(session.currentCompanyId) : null)
const loadTasks = () => Promise.all([loadToday(), loadNeedsYou(), loadTold()])

const hasTold = computed(() => session.isOwner && Boolean(told.data?.length))

/** The request that was answered last: its card is gone, so say what happens now. */
const decided = ref(null)

watch(
  () => session.currentCompanyId,
  (companyId) => {
    decided.value = null
    if (!companyId) return
    org.load(companyId)
    loadTasks()
  },
  { immediate: true },
)
useFollowing(
  loadTasks,
  () => pollDelay(today.items ?? []),
  () => Boolean(session.currentCompanyId),
)

// The drawer saw a change first, for example after "Try again"
watch(
  () => shown.data?.status,
  () => {
    if (session.currentCompanyId) loadTasks()
  },
)
// "Open tasks" is one of the key numbers
const moving = computed(() => today.items?.filter(isMoving).length ?? 0)
watch(moving, () => {
  if (!session.currentCompanyId) return
  overview.load(session.currentCompanyId)
  // Whoever just stopped may have done so to ask the owner something, or did it alone
  loadNeedsYou()
  loadTold()
})

/** Orders change the key numbers, and a change starts new work. */
async function afterDecision(approval) {
  overview.load(session.currentCompanyId)
  await loadTasks()
  if (!approval) return
  decided.value = approval
  // The tall card is gone, which would leave the owner far down the page
  window.scrollTo({ top: 0 })
}

const news = computed(() => {
  const answered = decided.value
  if (!answered || approvals.data?.some((waiting) => waiting.task_id === answered.task_id)) return ''
  if (answered.status === 'approved') return answered.outcome?.headline ?? 'You approved this.'
  const task = today.items?.find(({ id }) => id === answered.task_id)
  const { nothing } = requestWords(answered.card)
  if (!task || !isMoving(task)) return task?.status_reason ?? nothing
  const why = answered.status === 'outdated' ? `${answered.reason} ` : ''
  const who = org.nameOf(answered.requested_by_id)
  return `${why}${nothing} ${who} is preparing a new request for you. It usually takes about half a minute.`
})
</script>

<template>
  <section
    v-if="!session.currentMembership"
    class="page page-narrow"
  >
    <header>
      <h1>Set up your company</h1>
      <p class="muted">
        Tell us about your business in your own words. Your new CEO reads it and shows you the
        departments and the AI team that fit; nothing is created before you say so.
      </p>
    </header>
    <AddCompany />
  </section>

  <section
    v-else
    class="page"
  >
    <header class="page-header">
      <div>
        <h1>{{ session.currentMembership.company_name }}</h1>
        <p class="muted">
          What needs you, and how the business is doing.
        </p>
      </div>
    </header>
    <div aria-live="polite">
      <Message
        v-if="news"
        :severity="decided.status === 'approved' ? 'success' : 'info'"
        closable
        @close="decided = null"
      >
        {{ news }}
        <button
          v-if="decided.status === 'approved'"
          type="button"
          class="link-button"
          @click="openTask(decided.task_id)"
        >
          See it again
        </button>
      </Message>
    </div>
    <!-- What needs the owner comes first, on a laptop and on a phone (design-v3 section 11).
         Sprints 11 and 12 put their boxes above it. -->
    <FirstStepsCard
      v-if="session.isOwner"
      :key="`first-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />
    <div class="home-parts">
      <TaskPanel
        v-if="session.isOwner"
        class="needs-you"
        :class="{ urgent: needsYou.items?.length }"
        short
        title="Needs you"
        empty-text="Nothing needs you right now."
        :list="needsYou"
        @open="openTask"
        @retry="loadNeedsYou"
      >
        <template #task="{ task }">
          <li
            v-if="requestOf(task)"
            class="request"
          >
            <ApprovalCard
              :company-id="session.currentCompanyId"
              :approval="requestOf(task)"
              @decided="afterDecision"
              @open="openTask"
            />
          </li>
          <TaskLine
            v-else
            :task="task"
            @open="openTask"
          />
        </template>
      </TaskPanel>
      <ToldPanel
        v-if="hasTold"
        :company-id="session.currentCompanyId"
        :done="told.data"
        @open="openTask"
        @seen="loadTold"
      />
      <WritePanel
        v-if="session.isOwner"
        :company-id="session.currentCompanyId"
      />
      <div class="home-pair">
        <BriefPanel
          v-if="session.isOwner"
          @open="openTask"
        />
        <KeyNumbersPanel :company-id="session.currentCompanyId" />
      </div>
      <InsightsPanel
        v-if="session.isOwner"
        :company-id="session.currentCompanyId"
      />
      <TaskPanel
        title="Team today"
        empty-text="Nobody has done anything yet today. Work starts by itself, or you can ask your CEO for it."
        :list="today"
        :most="TEAM_LINES"
        @open="openTask"
        @retry="loadToday"
      >
        <template #more>
          <RouterLink
            :to="{ name: 'office' }"
            class="link-button"
          >
            See everybody in the office
          </RouterLink>
        </template>
      </TaskPanel>
    </div>
  </section>
</template>

<style scoped>
.home-parts {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.needs-you.urgent {
  border: 2px solid var(--p-amber-400);
  background: var(--p-amber-50);
}

.home-pair {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr));
  gap: 1rem;
}

.request {
  padding: 0.75rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.request:first-child {
  border-top: 0;
}
</style>
