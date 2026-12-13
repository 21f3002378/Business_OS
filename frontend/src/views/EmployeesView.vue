<script setup>
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import { computed, watch } from 'vue'

import EmployeeProfileDrawer from '@/components/EmployeeProfileDrawer.vue'
import HireBox from '@/components/HireBox.vue'
import MemberKindTag from '@/components/MemberKindTag.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useSelectedMember } from '@/composables/useSelectedMember.js'
import { memberStatusLabel } from '@/lib/labels.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const org = useOrgStore()
const { selectedMemberId, openMember, closeMember } = useSelectedMember()
const { openTask } = useOpenTask()

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (companyId) org.load(companyId)
  },
  { immediate: true },
)

const rows = computed(() =>
  (org.graph?.members ?? []).map((member) => ({
    id: member.id,
    name: member.display_name,
    title: member.title,
    kind: member.kind,
    department: org.departmentsById.get(member.department_id)?.name ?? '',
    reportsTo: org.membersById.get(member.reports_to_id)?.display_name ?? 'You, the owner',
    status: memberStatusLabel(member.status),
  })),
)

function retry() {
  org.load(session.currentCompanyId, { force: true })
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Employees</h1>
        <p class="muted">
          Everyone on your team, AI and human. Select a name to see their profile.
        </p>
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
    <DataTable
      v-else
      :value="rows"
      data-key="id"
      size="small"
      class="employees-table"
    >
      <template #empty>
        This company has no employees yet.
      </template>
      <Column header="Name">
        <template #body="{ data }">
          <button
            type="button"
            class="link-button"
            @click="openMember(data.id)"
          >
            {{ data.name }}
          </button>
        </template>
      </Column>
      <Column
        field="title"
        header="Job"
      />
      <Column header="Type">
        <template #body="{ data }">
          <MemberKindTag :kind="data.kind" />
        </template>
      </Column>
      <Column
        field="department"
        header="Department"
      />
      <Column
        field="reportsTo"
        header="Reports to"
      />
      <Column
        field="status"
        header="Status"
      />
    </DataTable>

    <HireBox
      v-if="session.isOwner && session.currentCompanyId"
      :company-id="session.currentCompanyId"
      @asked="openTask($event.id)"
    />

    <EmployeeProfileDrawer
      :member-id="selectedMemberId"
      @close="closeMember"
    />
  </section>
</template>

<style scoped>
.employees-table {
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
  overflow: hidden;
}
</style>
