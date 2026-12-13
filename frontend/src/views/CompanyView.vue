<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { watch } from 'vue'

import ArchiveCompany from '@/components/ArchiveCompany.vue'
import EmployeeProfileDrawer from '@/components/EmployeeProfileDrawer.vue'
import MemberKindTag from '@/components/MemberKindTag.vue'
import OrgTree from '@/components/OrgTree.vue'
import { useSelectedMember } from '@/composables/useSelectedMember.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const org = useOrgStore()
const { selectedMemberId, openMember, closeMember } = useSelectedMember()

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (companyId) org.load(companyId)
  },
  { immediate: true },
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
          Who works here and who reports to whom. Select someone to see their profile.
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
    <OrgTree
      v-else-if="org.tree.length"
      :roots="org.tree"
      @select="openMember"
    />
    <p
      v-else
      class="muted"
    >
      This company has no employees yet.
    </p>

    <ArchiveCompany
      v-if="session.isOwner"
      :key="session.currentCompanyId"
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

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
}
</style>
