<script setup>
import OrgTreeNode from '@/components/OrgTreeNode.vue'

defineProps({
  /** @type {import('vue').PropType<import('@/lib/orgTree.js').OrgNode[]>} */
  roots: { type: Array, required: true },
})

const emit = defineEmits({
  /** @param {string} memberId */
  select: (memberId) => typeof memberId === 'string',
})
</script>

<template>
  <div class="org-chart">
    <ul class="org-roots">
      <OrgTreeNode
        v-for="node in roots"
        :key="node.member.id"
        :node="node"
        @select="emit('select', $event)"
      />
    </ul>
  </div>
</template>

<!-- Not scoped: the same rules style every level of the recursive OrgTreeNode. -->
<style>
.org-chart {
  --org-line: var(--p-surface-300);
  --org-gap: 1.5rem;

  overflow-x: auto;
  padding: 0.5rem 0 1rem;
}

.org-chart ul {
  display: flex;
  justify-content: center;
  position: relative;
  margin: 0;
  padding: var(--org-gap) 0 0;
  list-style: none;
}

.org-chart .org-roots {
  width: max-content;
  min-width: 100%;
  padding-top: 0;
}

.org-chart li {
  display: flex;
  flex-direction: column;
  align-items: center;
  position: relative;
  padding: var(--org-gap) 0.375rem 0;
}

.org-chart .org-roots > li {
  padding-top: 0;
}

/* Reporting lines: a line down from each manager, a rail across the row,
   and a short line down to each card. An only child needs just the first. */
.org-chart .org-children::before {
  content: '';
  position: absolute;
  top: 0;
  left: 50%;
  height: var(--org-gap);
  border-left: 1px solid var(--org-line);
}

.org-chart .org-children > li::before,
.org-chart .org-children > li::after {
  content: '';
  position: absolute;
  top: 0;
  right: 50%;
  width: 50%;
  height: var(--org-gap);
  border-top: 1px solid var(--org-line);
}

.org-chart .org-children > li::after {
  right: auto;
  left: 50%;
  border-left: 1px solid var(--org-line);
}

.org-chart .org-children > li:first-child::before,
.org-chart .org-children > li:last-child::after {
  border: 0 none;
}

.org-chart .org-children > li:last-child::before {
  border-right: 1px solid var(--org-line);
  border-radius: 0 6px 0 0;
}

.org-chart .org-children > li:first-child::after {
  border-radius: 6px 0 0 0;
}

.org-chart .org-children > li:only-child {
  padding-top: 0;
}

.org-chart .org-children > li:only-child::before,
.org-chart .org-children > li:only-child::after {
  display: none;
}

.org-chart .member-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.125rem;
  width: 12rem;
  padding: 0.75rem 1rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
  background: var(--p-content-background);
  box-shadow: 0 1px 2px rgb(0 0 0 / 0.05);
  color: inherit;
  font: inherit;
  text-align: center;
  cursor: pointer;
}

.org-chart .member-card:hover {
  border-color: var(--p-primary-color);
}

.org-chart .member-card:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.org-chart .member-name {
  font-weight: 600;
}

.org-chart .member-title {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.org-chart .member-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
  margin-top: 0.375rem;
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
}

/* Phones: an indented list instead of a wide chart. */
@media (max-width: 40rem) {
  .org-chart ul,
  .org-chart .org-roots {
    display: block;
    width: auto;
    padding: 0;
  }

  .org-chart .org-children {
    margin-left: 0.75rem;
    padding-left: 0.75rem;
    border-left: 1px solid var(--org-line);
  }

  .org-chart li,
  .org-chart .org-roots > li,
  .org-chart .org-children > li:only-child {
    display: block;
    padding: 0.5rem 0 0;
  }

  .org-chart .org-children > li::before,
  .org-chart .org-children > li::after,
  .org-chart .org-children::before {
    display: none;
  }

  .org-chart .member-card {
    align-items: flex-start;
    width: 100%;
    text-align: left;
  }

  .org-chart .member-meta {
    justify-content: flex-start;
  }
}
</style>
