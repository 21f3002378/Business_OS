<script setup>
import { computed, watch } from 'vue'
import { useRouter } from 'vue-router'

import CreateCompanyForm from '@/components/CreateCompanyForm.vue'
import EmptyPanel from '@/components/EmptyPanel.vue'
import KeyNumbersPanel from '@/components/KeyNumbersPanel.vue'
import TaskPanel from '@/components/TaskPanel.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { usePolling } from '@/composables/usePolling.js'
import { isMoving, pollDelay } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'
import { useOverviewStore } from '@/stores/overview.js'
import { useSessionStore } from '@/stores/session.js'
import { useNeedsYouStore, useOpenTaskStore, useTodayStore } from '@/stores/tasks.js'

const session = useSessionStore()
const router = useRouter()
const org = useOrgStore()
const overview = useOverviewStore()
const today = useTodayStore()
const needsYou = useNeedsYouStore()
const shown = useOpenTaskStore()
const { openTask } = useOpenTask()

const loadToday = () => today.load(session.currentCompanyId, { view: 'today' })
const loadNeedsYou = () => needsYou.load(session.currentCompanyId, { view: 'needs_you' })
const loadTasks = () => Promise.all([loadToday(), loadNeedsYou()])

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (!companyId) return
    org.load(companyId)
    loadTasks()
  },
  { immediate: true },
)
usePolling(loadTasks, () => (session.currentCompanyId ? pollDelay(today.items ?? []) : null))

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
  if (session.currentCompanyId) overview.load(session.currentCompanyId)
})

function showOrg() {
  router.push({ name: 'company' })
}
</script>

<template>
  <section
    v-if="!session.currentMembership"
    class="page page-narrow"
  >
    <header>
      <h1>Set up your company</h1>
      <p class="muted">
        Pick the type of business closest to yours. BusinessOS sets up its departments and an AI
        team to match.
      </p>
    </header>
    <CreateCompanyForm @created="showOrg" />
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
    <!-- In this order on a phone too: what needs the owner comes first (design-v3 section 11) -->
    <div class="panel-grid">
      <TaskPanel
        title="Needs you"
        empty-text="Nothing needs you right now."
        :list="needsYou"
        @open="openTask"
        @retry="loadNeedsYou"
      />
      <EmptyPanel
        title="Today's brief"
        text="Each morning your CEO will write a short summary of the business here."
      />
      <KeyNumbersPanel :company-id="session.currentCompanyId" />
      <TaskPanel
        title="Team today"
        empty-text="Nobody has done anything yet today. Work starts by itself, or you can ask for it on an employee's profile."
        :list="today"
        @open="openTask"
        @retry="loadToday"
      />
    </div>
  </section>
</template>

<style scoped>
.panel-grid {
  display: grid;
  /* Two columns on a laptop (four panels make a square), one on a phone. */
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 26rem), 1fr));
  gap: 1rem;
}
</style>
