<script setup>
import Drawer from 'primevue/drawer'
import { computed } from 'vue'

import MemberKindTag from '@/components/MemberKindTag.vue'
import { memberStatusLabel } from '@/lib/labels.js'
import { useOrgStore } from '@/stores/org.js'

const props = defineProps({
  /** The member to show; null keeps the drawer closed. */
  memberId: { type: String, default: null },
})

const emit = defineEmits(['close'])

const org = useOrgStore()

const member = computed(() => (props.memberId ? (org.membersById.get(props.memberId) ?? null) : null))
const department = computed(() =>
  member.value?.department_id ? (org.departmentsById.get(member.value.department_id) ?? null) : null,
)
const manager = computed(() =>
  member.value?.reports_to_id ? (org.membersById.get(member.value.reports_to_id) ?? null) : null,
)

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
    :style="{ width: 'min(28rem, 100vw)' }"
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

      <section class="profile-section">
        <h3>What I can do</h3>
        <p class="muted">
          Coming soon: what this employee may do alone, what needs your approval, and what they
          may never do.
        </p>
      </section>
      <section class="profile-section">
        <h3>Activity</h3>
        <p class="muted">
          Coming soon: each piece of work, in plain sentences.
        </p>
      </section>
      <section class="profile-section">
        <h3>Performance</h3>
        <p class="muted">
          Coming soon: tasks done, on-time rate and cost this month.
        </p>
      </section>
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

.profile-section {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
</style>
