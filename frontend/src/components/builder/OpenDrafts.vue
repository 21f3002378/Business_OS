<script setup>
import { RouterLink } from 'vue-router'

import ThrowAway from '@/components/builder/ThrowAway.vue'
import { formatMoment } from '@/lib/format.js'
import { useSessionStore } from '@/stores/session.js'

/** Companies that were described and not created yet. */

const session = useSessionStore()

const LONGEST = 120
/** @param {string} text */
const short = (text) => (text.length > LONGEST ? `${text.slice(0, LONGEST).trim()}…` : text)
</script>

<template>
  <section
    v-if="session.drafts.length"
    class="section"
  >
    <h2>Not finished yet</h2>
    <ul>
      <li
        v-for="draft in session.drafts"
        :key="draft.company_id"
      >
        <RouterLink :to="{ name: 'plan', params: { companyId: draft.company_id } }">
          {{ draft.description ? short(draft.description) : 'You tick the boxes' }}
        </RouterLink>
        <small class="muted">
          {{ draft.is_sample ? 'Sample company' : 'Real company' }}, started
          {{ formatMoment(draft.started_at) }}
        </small>
        <ThrowAway :company-id="draft.company_id" />
      </li>
    </ul>
  </section>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.75rem 0;
  border-top: 1px solid var(--p-content-border-color);
  overflow-wrap: anywhere;
}

a {
  color: var(--p-primary-color);
  font-weight: 500;
}
</style>
