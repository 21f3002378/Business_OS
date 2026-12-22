<script setup>
defineProps({
  label: { type: String, required: true },
  /** Already formatted; null when there is nothing to show yet. */
  value: { type: String, default: null },
  /** One detail that helps to read the number. */
  note: { type: String, default: null },
})
</script>

<template>
  <div class="stat">
    <dt>{{ label }}</dt>
    <dd
      class="stat-value"
      :class="{ 'stat-empty': value === null }"
    >
      {{ value ?? 'No data yet' }}
    </dd>
    <dd
      v-if="note"
      class="stat-note"
    >
      {{ note }}
    </dd>
  </div>
</template>

<style scoped>
.stat {
  min-width: 0;
}

dt {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.stat-value {
  font-size: 1.5rem;
  font-weight: 650;
  line-height: 1.3;
}

.stat-empty {
  color: var(--p-text-muted-color);
  font-size: 1rem;
  font-weight: 400;
  line-height: 1.95;
}

.stat-note {
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
}
</style>
