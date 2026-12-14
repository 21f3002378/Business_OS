<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import AiAgreement from '@/components/AiAgreement.vue'
import ArchiveCompany from '@/components/ArchiveCompany.vue'
import FillWithRecords from '@/components/builder/FillWithRecords.vue'
import EmployeeProfileDrawer from '@/components/EmployeeProfileDrawer.vue'
import MemberKindTag from '@/components/MemberKindTag.vue'
import OrgTree from '@/components/OrgTree.vue'
import ProcessLens from '@/components/ProcessLens.vue'
import RunningProcesses from '@/components/RunningProcesses.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useSelectedMember } from '@/composables/useSelectedMember.js'
import { livePollDelay, pairsOf } from '@/lib/live.js'
import { partsOf } from '@/lib/orgTree.js'
import { useLiveStatusStore } from '@/stores/live.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const org = useOrgStore()
const live = useLiveStatusStore()
const { openTask } = useOpenTask()
const { selectedMemberId, openMember, closeMember } = useSelectedMember()

/** The process the owner looks at, if any: the chart numbers who takes part. */
const chosen = ref(null)
const parts = computed(() => {
  const plan = org.graph?.processes?.find(({ key }) => key === chosen.value)
  return plan ? partsOf(plan) : null
})

watch(
  () => session.currentCompanyId,
  (companyId) => {
    chosen.value = null
    if (!companyId) return
    org.load(companyId)
    live.load(companyId)
  },
  { immediate: true },
)
const look = () => live.load(session.currentCompanyId)
useFollowing(
  look,
  () => livePollDelay(live.data),
  () => Boolean(session.currentCompanyId),
)

/** Null until it is known: the chart is drawn without it. */
const now = computed(
  () =>
    live.data && {
      members: new Map(live.data.members.map((member) => [member.member_id, member])),
      pairs: pairsOf(live.data.handovers),
      nameOf: org.nameOf,
    },
)

function retry() {
  org.load(session.currentCompanyId, { force: true })
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Company</h1>
        <p class="muted">
          Who works here, and what they are doing now. Select someone to see their profile.
        </p>
        <p v-if="org.graph?.lines.length">
          {{ org.graph.lines.join(' · ') }}
        </p>
      </div>
      <div
        class="legend"
        aria-label="Legend"
      >
        <span class="legend-item"><MemberKindTag kind="ai" /> AI employee</span>
        <span class="legend-item"><MemberKindTag kind="human" /> Person</span>
      </div>
    </header>

    <FillWithRecords
      v-if="session.isOwner && session.currentMembership.is_sample"
      :company-id="session.currentCompanyId"
      @asked="look"
    />

    <RunningProcesses
      v-if="live.data?.processes.length"
      :processes="live.data.processes"
      @open="openTask"
    />

    <Message
      v-if="org.error"
      severity="error"
    >
      {{ org.error.message }}
      <Button
        label="Try again"
        link
        size="small"
        @click="retry"
      />
    </Message>
    <p
      v-else-if="!org.graph"
      class="muted"
    >
      Loading your team...
    </p>
    <template v-else-if="org.tree.length">
      <ProcessLens
        v-if="org.graph.processes?.length"
        v-model="chosen"
        :processes="org.graph.processes"
      />
      <OrgTree
        :roots="org.tree"
        :live="now"
        :parts="parts"
        @select="openMember"
        @open="openTask"
      />
    </template>
    <p
      v-else
      class="muted"
    >
      This company has no employees yet.
    </p>

    <details v-if="org.graph?.limits.length">
      <summary>What no AI employee may ever do here</summary>
      <dl>
        <template
          v-for="limit in org.graph.limits"
          :key="limit.title"
        >
          <dt>{{ limit.title }}</dt>
          <dd>{{ limit.text }}</dd>
        </template>
      </dl>
    </details>

    <AiAgreement
      v-if="session.isOwner && !session.currentMembership.is_sample"
      :key="session.currentCompanyId"
      :company-id="session.currentCompanyId"
    />

    <ArchiveCompany
      v-if="session.isOwner"
      :key="`archive-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
      :name="session.currentMembership.company_name"
    />

    <EmployeeProfileDrawer
      :member-id="selectedMemberId"
      @close="closeMember"
    />
  </section>
</template>

<style scoped>
.legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

summary {
  color: var(--p-primary-color);
  font-weight: 500;
  cursor: pointer;
}

dt {
  margin-top: 0.5rem;
  font-weight: 600;
}

dd {
  margin: 0;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
}
</style>
