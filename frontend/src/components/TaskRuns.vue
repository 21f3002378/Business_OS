<script setup>
import { formatCount, formatMicros, formatMoment } from '@/lib/format.js'

defineProps({
  runs: {
    type: /** @type {import('vue').PropType<import('@/api/tasks.js').Run[]>} */ (Array),
    required: true,
  },
})

const ENDED = {
  running: 'working now',
  done: 'finished',
  failed: 'did not finish',
  waiting: 'has to wait',
  abandoned: 'was interrupted',
}

/** @param {import('@/api/tasks.js').Run} run */
function used(run) {
  const tokens = run.tokens_in + run.tokens_out
  if (!tokens) return null
  const cost = run.cost_micros === null ? '' : `, worth about ${formatMicros(run.cost_micros)}`
  return `The AI read and wrote ${formatCount(tokens)} tokens${cost}.`
}

/** @param {import('@/api/tasks.js').Step} step */
function details(step) {
  const seconds = step.latency_ms === null ? null : `${(step.latency_ms / 1000).toFixed(1)} s`
  return [step.model, seconds].filter(Boolean).join(', ')
}
</script>

<template>
  <div class="runs">
    <section
      v-for="run in runs"
      :key="run.attempt"
    >
      <h4>
        Try {{ run.attempt }}, {{ formatMoment(run.started_at) }}: {{ ENDED[run.status] }}
      </h4>
      <ol>
        <li
          v-for="step in run.steps"
          :key="step.seq"
        >
          {{ step.label }}
          <small class="muted">{{ details(step) }}</small>
          <p
            v-for="problem in step.problems"
            :key="problem"
            class="problem"
          >
            {{ problem }}
          </p>
          <p
            v-if="step.error"
            class="problem"
          >
            {{ step.kind === 'model' ? 'This model did not answer.' : 'This did not work.' }}
            {{ step.error }}
          </p>
        </li>
      </ol>
      <small
        v-if="used(run)"
        class="muted"
      >{{ used(run) }}</small>
    </section>
  </div>
</template>

<style scoped>
.runs {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  font-size: 0.875rem;
}

h4 {
  margin: 0;
  font-weight: 600;
}

ol {
  margin: 0.25rem 0;
  padding-left: 1.5rem;
}

li {
  padding: 0.125rem 0;
}

.problem {
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
}
</style>
