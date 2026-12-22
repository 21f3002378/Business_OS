<script setup>
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { listInternalOrders } from '@/api/clientWork.js'
import { askedLine, stageOf } from '@/lib/clientWork.js'
import { formatDay } from '@/lib/format.js'

/**
 * Work one team asked of another (S45-12, D278), in the room of a team: what was asked of it
 * and what it asked of others. A press opens the order on the Clients page. Owner only.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  departmentId: { type: String, required: true },
})

/** @type {import('vue').Ref<import('@/api/clientWork.js').Between[] | null>} */
const orders = ref(null)
const failed = ref(false)

async function load() {
  const asked = [props.companyId, props.departmentId]
  failed.value = false
  try {
    const answer = await listInternalOrders(...asked)
    // The owner went to another room while it loaded
    if (asked[1] === props.departmentId) orders.value = answer.orders
  } catch {
    failed.value = true
  }
}
watch(() => [props.companyId, props.departmentId], load, { immediate: true })

const ofThis = computed(
  () => orders.value?.filter((each) => each.for_team.team_id === props.departmentId) ?? [],
)
const byThis = computed(
  () => orders.value?.filter((each) => each.asked_by.team_id === props.departmentId) ?? [],
)
const lists = computed(() => [
  { key: 'of', title: 'Asked of this team', rows: ofThis.value },
  { key: 'by', title: 'Asked by this team', rows: byThis.value },
])
</script>

<template>
  <section
    v-if="failed || ofThis.length || byThis.length"
    class="between"
    aria-label="Between teams"
  >
    <h3>Between teams</h3>
    <p
      v-if="failed"
      class="muted"
    >
      The work between teams could not be loaded.
    </p>
    <template v-else>
      <div
        v-for="list in lists.filter((each) => each.rows.length)"
        :key="list.key"
      >
        <h4>{{ list.title }}</h4>
        <ul>
          <li
            v-for="row in list.rows"
            :key="row.enquiry_id"
          >
            <RouterLink
              class="row"
              :to="{ name: 'clients', hash: `#enquiry-${row.enquiry_id}` }"
            >
              <span class="title">{{ row.title }}</span>
              <small class="muted">{{ askedLine(row) }}</small>
              <small class="muted">{{ formatDay(row.asked_on) }}</small>
              <Tag
                :value="stageOf(row).label"
                :severity="stageOf(row).severity"
              />
            </RouterLink>
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>

<style scoped>
.between {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

h3,
h4 {
  margin: 0;
}

h4 {
  font-size: 0.9rem;
  font-weight: 600;
}

ul {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0.25rem 0 0;
  padding: 0;
  list-style: none;
}

.row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.125rem 0.75rem;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
  color: inherit;
  text-decoration: none;
}

.row:hover,
.row:focus-visible {
  background: var(--p-content-hover-background);
}

.title {
  grid-column: 1 / -1;
  overflow-wrap: anywhere;
}
</style>
