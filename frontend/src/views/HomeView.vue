<script setup>
import { askForWork } from '@/api/tasks.js'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import ApprovalCard from '@/components/home/ApprovalCard.vue'
import BriefPanel from '@/components/home/BriefPanel.vue'
import AddCompany from '@/components/builder/AddCompany.vue'
import FirstStepsCard from '@/components/home/FirstStepsCard.vue'
import InsightsPanel from '@/components/home/InsightsPanel.vue'
import WritePanel from '@/components/home/WritePanel.vue'
import ListReminders from '@/components/home/ListReminders.vue'
import PeopleOpenWork from '@/components/people/PeopleOpenWork.vue'
import KeyNumbersPanel from '@/components/home/KeyNumbersPanel.vue'
import TaskLine from '@/components/home/TaskLine.vue'
import TaskPanel from '@/components/home/TaskPanel.vue'
import ToldPanel from '@/components/home/ToldPanel.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { t } from '@/lib/i18n.js'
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
/** A material that is gone today and that nobody is restocking yet. */
const runsOut = computed(() => (session.isOwner && overview.data?.runs_out) || null)
const restocking = ref(false)
const restockError = ref('')
async function askRestock() {
  if (restocking.value || !runsOut.value) return
  restocking.value = true
  restockError.value = ''
  const companyId = session.currentCompanyId
  try {
    await askForWork(companyId, { memberId: runsOut.value.member_id, type: runsOut.value.type })
    await Promise.all([overview.load(companyId), loadTasks()])
  } catch (e) {
    restockError.value = e.message
  } finally {
    restocking.value = false
  }
}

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
  if (answered.status === 'approved') return answered.outcome?.headline ?? t('home.approved')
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
      <h1>{{ t('home.setup.title') }}</h1>
      <p class="muted">
        {{ t('home.setup.text') }}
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
        <h1 data-own-words>
          {{ session.currentMembership.company_name }}
        </h1>
        <p class="muted">
          {{ session.isOwner ? t('home.sub') : 'Your work, and what waits for you.' }}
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
          {{ t('home.see_again') }}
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
    <ListReminders />
    <PeopleOpenWork
      v-if="session.isOwner"
      :key="`people-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />
    <div class="home-parts">
      <section
        v-if="runsOut"
        class="runs-out"
        aria-labelledby="runs-out-title"
      >
        <p id="runs-out-title">
          {{ t('home.runs_out', { material: runsOut.material }) }}
        </p>
        <Button
          :label="t('home.ask_restock')"
          :loading="restocking"
          @click="askRestock"
        />
        <p
          v-if="restockError"
          class="problem"
          role="alert"
        >
          {{ restockError }}
        </p>
      </section>
      <RouterLink
        v-if="session.isOwner && overview.data?.budget"
        :to="{ name: 'use' }"
        class="budget-line"
      >
        {{ t('home.budget_near', { spent: overview.data.budget.spent, budget: overview.data.budget.monthly_credits }) }}
      </RouterLink>
      <TaskPanel
        v-if="session.isOwner && (!runsOut || needsYou.items?.length)"
        class="needs-you"
        :class="{ urgent: needsYou.items?.length }"
        short
        :title="t('home.needs_you')"
        :empty-text="t('home.needs_you.empty')"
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
        :title="t('home.team_today')"
        :empty-text="t('home.team_today.empty')"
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
            {{ t('home.see_office') }}
          </RouterLink>
        </template>
      </TaskPanel>
    </div>
  </section>
</template>

<style scoped>
.budget-line {
  display: block;
  padding: 0.75rem 1rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 12px;
  color: inherit;
  text-decoration: none;
}

.runs-out {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 1rem 1.25rem;
  border-radius: 1rem;
  background: var(--p-amber-50, #fffbeb);
  border: 1px solid var(--p-amber-200, #fde68a);
}

.runs-out p {
  margin: 0;
  font-weight: 600;
}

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
