<script setup>
import { RouterLink, RouterView, useRoute } from 'vue-router'

const route = useRoute()

/** Everything the owner decides about the company, on one page with five parts. */
const PARTS = [
  { name: 'decisions', label: 'Decisions' },
  { name: 'rules', label: 'Rules' },
  { name: 'workflows', label: 'Workflows' },
  { name: 'team', label: 'Team' },
  { name: 'this-company', label: 'This company' },
  { name: 'use', label: 'Use' },
  { name: 'lists', label: 'Lists' },
  { name: 'files', label: 'Files' },
  { name: 'machines', label: 'Machines' },
]
</script>

<template>
  <nav
    class="control-parts"
    aria-label="Control"
  >
    <RouterLink
      v-for="part in PARTS"
      :key="part.name"
      :to="{ name: part.name }"
      :class="{ 'router-link-active': route.meta.under === part.name }"
    >
      {{ part.label }}
    </RouterLink>
  </nav>
  <RouterView />
</template>

<style scoped>
.control-parts {
  display: flex;
  gap: 0.25rem;
  /* "safe": when the tabs are wider than the screen, the first one stays reachable */
  justify-content: safe center;
  padding: 0.5rem 1rem 0;
  overflow-x: auto;
}

.control-parts a {
  padding: 0.5rem 0.875rem;
  border-bottom: 3px solid transparent;
  color: var(--p-text-muted-color);
  font-weight: 600;
  text-decoration: none;
  white-space: nowrap;
}

.control-parts a.router-link-active {
  border-color: var(--p-primary-color);
  color: var(--p-primary-700);
}
</style>
