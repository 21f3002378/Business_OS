<script setup>
import Tag from 'primevue/tag'

import { formatMoment } from '@/lib/format.js'
import { partWho, taskState, waitDeadline } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'

/** Work that several employees do together, and how far each one is. */

defineProps({
  /** @type {import('vue').PropType<import('@/api/live.js').Process[]>} */
  processes: { type: Array, required: true },
})

const emit = defineEmits(['open'])

const org = useOrgStore()

/**
 * The parts of the colleagues, and at the end the one who leads it.
 * @param {import('@/api/live.js').Process} process
 */
const stepsOf = (process) => [
  ...process.steps.map((step) => ({ ...step, who: partWho(step, org.nameOf) })),
  {
    task_id: process.task_id,
    title: process.status === 'waiting_approval' ? 'Your answer' : 'Result',
    who: org.nameOf(process.leader_id),
    // While colleagues work, the one who leads has not started this step
    status: process.status === 'waiting_children' ? 'pending' : process.status,
  },
]
</script>

<template>
  <section
    class="section"
    aria-live="polite"
  >
    <h2>What is going on</h2>
    <div
      v-for="process in processes"
      :key="process.task_id"
      class="panel process"
    >
      <div>
        <button
          type="button"
          class="link-button"
          @click="emit('open', process.task_id)"
        >
          {{ process.name }}
        </button>
        <small class="muted">
          {{ org.nameOf(process.leader_id) }} leads it. Started {{ formatMoment(process.started_at) }}.
          {{ process.because ? `Why: ${process.because}.` : '' }}
        </small>
      </div>
      <ol>
        <li
          v-for="step in stepsOf(process)"
          :key="step.task_id"
        >
          <button
            type="button"
            class="step"
            @click="emit('open', step.task_id)"
          >
            <span>{{ step.title }}</span>
            <small class="muted">{{ step.who }}</small>
            <small
              v-if="waitDeadline(step)"
              class="muted"
            >
              {{ waitDeadline(step).label }} {{ formatMoment(waitDeadline(step).at) }}
            </small>
            <Tag
              :value="taskState(step).label"
              :severity="taskState(step).severity"
              class="state"
            />
          </button>
        </li>
      </ol>
    </div>
  </section>
</template>

<style scoped>
.process {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 0.75rem 1rem;
}

.process small {
  display: block;
}

ol {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  position: relative;
}

/* An arrow from each step to the next */
li:not(:last-child)::after {
  content: '→';
  position: absolute;
  top: 50%;
  right: -1.25rem;
  color: var(--p-text-muted-color);
  transform: translateY(-50%);
}

.step {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.125rem;
  height: 100%;
  padding: 0.5rem 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.step:hover {
  border-color: var(--p-primary-color);
}

.step:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.state {
  margin-top: 0.25rem;
  font-size: 0.75rem;
}

@media (max-width: 40rem) {
  ol {
    flex-direction: column;
  }

  li:not(:last-child)::after {
    display: none;
  }

  .step {
    width: 100%;
  }
}
</style>
