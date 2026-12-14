<script setup>
import Button from 'primevue/button'
import { computed } from 'vue'

import { useOrgStore } from '@/stores/org.js'

/** Choose a process and read who takes part, in which order. The chart shows the same numbers. */

const props = defineProps({
  processes: {
    type: /** @type {import('vue').PropType<import('@/api/companies.js').ProcessPlan[]>} */ (Array),
    required: true,
  },
})

/** The key of the chosen process; null shows the chart as it always is. */
const chosen = defineModel({ type: String, default: null })

const org = useOrgStore()

const plan = computed(() => props.processes.find(({ key }) => key === chosen.value) ?? null)
const together = computed(() => {
  const numbers = (plan.value?.steps ?? []).map(({ number }) => number)
  return new Set(numbers).size < numbers.length
})
</script>

<template>
  <section
    class="section lens"
    aria-label="How work goes through the company"
  >
    <div class="choices">
      <span>Show how this goes:</span>
      <Button
        v-for="process in processes"
        :key="process.key"
        :label="process.name"
        size="small"
        severity="secondary"
        :outlined="chosen !== process.key"
        :aria-pressed="chosen === process.key"
        @click="chosen = chosen === process.key ? null : process.key"
      />
    </div>
    <div
      v-if="plan"
      class="panel plan"
      aria-live="polite"
    >
      <ul>
        <li
          v-for="step in plan.steps"
          :key="`${step.number}-${step.member_id}-${step.title}`"
        >
          <strong>{{ step.number }}.</strong> {{ org.nameOf(step.member_id) }}: {{ step.title }}
        </li>
      </ul>
      <small class="muted">
        {{ together ? 'Steps with the same number happen at the same time.' : '' }}
        {{ plan.starts_when.length ? `Starts by itself: ${plan.starts_when.join('; ')}.` : 'It starts when you ask for it.' }}
      </small>
    </div>
  </section>
</template>

<style scoped>
.lens,
.plan {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.plan {
  padding: 0.75rem 1rem;
}

.choices {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

ul {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 1.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

@media (max-width: 40rem) {
  ul {
    flex-direction: column;
  }
}
</style>
