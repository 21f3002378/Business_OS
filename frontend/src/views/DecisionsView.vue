<script setup>
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import { watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import ProposalCards from '@/components/results/ProposalCards.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { endingOf } from '@/lib/decisions.js'
import { formatMoment } from '@/lib/format.js'
import { useDecisionsStore } from '@/stores/control.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const org = useOrgStore()
const decisions = useDecisionsStore()
const { openTask } = useOpenTask()

const load = () => decisions.load(session.currentCompanyId)

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (!companyId) return
    org.load(companyId)
    load()
  },
  { immediate: true },
)

/** Nothing loaded yet, so "try again" starts over; otherwise it continues the list. */
function retry() {
  if (decisions.items) decisions.loadMore()
  else load()
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Decisions</h1>
        <p class="muted">
          What your team asked you, what you decided, and what came of it. Open requests are on the
          Home page.
        </p>
      </div>
    </header>

    <ProposalCards
      heading
      class="from-head"
    />

    <p
      v-if="!decisions.items && !decisions.error"
      class="muted"
    >
      Loading the decisions...
    </p>
    <p
      v-else-if="decisions.items && !decisions.items.length"
      class="muted"
    >
      You have not decided anything here yet.
    </p>
    <ul
      v-if="decisions.items?.length"
      class="panel decisions"
    >
      <li
        v-for="decision in decisions.items"
        :key="decision.id"
      >
        <div class="text">
          <button
            type="button"
            class="link-button"
            @click="openTask(decision.task_id)"
          >
            {{ decision.summary }}
          </button>
          <p>
            {{ endingOf(decision).text }}
            <template v-if="decision.outcome">
              {{ decision.outcome.headline }}
            </template>
          </p>
          <blockquote v-if="decision.reason">
            {{ decision.reason }}
          </blockquote>
          <small class="muted">
            {{ org.nameOf(decision.requested_by_id) }} asked {{ formatMoment(decision.created_at) }},
            closed {{ formatMoment(decision.decided_at) }}
          </small>
        </div>
        <Tag
          :value="endingOf(decision).label"
          :severity="endingOf(decision).severity"
          class="state"
        />
      </li>
    </ul>

    <LoadError
      v-if="decisions.error"
      :message="decisions.error.message"
      @retry="retry"
    />
    <div v-else-if="decisions.nextCursor">
      <Button
        label="Show more"
        severity="secondary"
        outlined
        size="small"
        :loading="decisions.loading"
        @click="decisions.loadMore"
      />
    </div>
  </section>
</template>

<style scoped>
.from-head {
  margin-bottom: 1.5rem;
}

.decisions {
  margin: 0;
  padding: 0 1.25rem;
  list-style: none;
}

li {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.875rem 0;
}

li + li {
  border-top: 1px solid var(--p-content-border-color);
}

.text {
  min-width: 0;
  overflow-wrap: anywhere;
}

blockquote {
  margin: 0.25rem 0;
  padding-left: 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
}

.state {
  flex-shrink: 0;
  font-size: 0.75rem;
}
</style>
