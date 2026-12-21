<script setup>
import Card from 'primevue/card'
import { computed } from 'vue'

import { formatMoment } from '@/lib/format.js'
import { useOverviewStore } from '@/stores/overview.js'

/** The CEO's brief of this morning. The key numbers panel loads it and shows any error. */

const emit = defineEmits(['open'])

const overview = useOverviewStore()

const brief = computed(() => overview.data?.brief ?? null)
const noneYet = computed(() => {
  if (!overview.data) return 'Loading the brief...'
  const { next_brief_at: next } = overview.data
  return next
    ? `Your CEO writes a short summary of the business here every morning. The next one comes ${formatMoment(next)}.`
    : 'Nobody writes a morning brief in this company. In a new company your CEO does.'
})
</script>

<template>
  <Card class="brief-panel">
    <template #title>
      <h2>Today's brief</h2>
    </template>
    <template #content>
      <div
        v-if="brief"
        class="brief"
      >
        <p class="headline">
          {{ brief.headline }}
        </p>
        <p>{{ brief.advice }}</p>
        <small class="muted">
          Written {{ formatMoment(brief.written_at) }}.
          <button
            type="button"
            class="link-button"
            @click="emit('open', brief.task_id)"
          >
            See everything
          </button>
        </small>
      </div>
      <p
        v-else
        class="muted"
      >
        {{ noneYet }}
      </p>
    </template>
  </Card>
</template>

<style scoped>
.brief-panel {
  height: 100%;
}

.brief {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  overflow-wrap: anywhere;
}

.headline {
  font-weight: 600;
}
</style>
