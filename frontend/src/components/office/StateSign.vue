<script setup>
import { stateWord } from '@/lib/live.js'

/** A state as a small sign. Its word is there for screen readers, or beside it. */
const DRAWINGS = {
  with_colleagues: 'M4 2h8M4 14h8M5 2c0 4 6 4 6 6s-6 2-6 6M11 2c0 4-6 4-6 6s6 2 6 6',
  waits_for_you: 'M8 3v6M8 12.500v.500',
  needs_help: 'M8 3v6M8 12.500v.500',
  waits_for_owner: 'M8 4v4l3 2M8 1.500a6.500 6.500 0 1 0 0 13 6.500 6.500 0 0 0 0-13z',
  waiting: 'M8 4v4l3 2M8 1.500a6.500 6.500 0 1 0 0 13 6.500 6.500 0 0 0 0-13z',
  comes_next: 'M5 3l6 5-6 5',
}

defineProps({
  state: { type: String, default: undefined },
})
</script>

<template>
  <span
    v-if="state === 'working' || DRAWINGS[state]"
    class="state-sign"
    :class="`is-${state}`"
    :title="stateWord(state)"
  >
    <span
      v-if="state === 'working'"
      class="dots"
      aria-hidden="true"
    ><i /><i /><i /></span>
    <svg
      v-else
      viewBox="0 0 16 16"
      aria-hidden="true"
    ><path :d="DRAWINGS[state]" /></svg>
    <span class="visually-hidden">{{ stateWord(state) }}</span>
  </span>
</template>

<style scoped>
.state-sign {
  display: inline-grid;
  flex: none;
  place-items: center;
  width: 1.125rem;
  height: 1.125rem;
  border-radius: 50%;
  background: var(--p-primary-700);
  color: #fff;
}

.is-with_colleagues,
.is-waiting,
.is-comes_next {
  background: var(--p-surface-200);
  color: var(--p-surface-700);
}

.is-waits_for_you,
.is-needs_help {
  background: var(--p-amber-400);
  color: var(--p-amber-950);
}

svg {
  width: 0.75rem;
  height: 0.75rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
}

.dots {
  display: flex;
  gap: 2px;
}

.dots i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: currentColor;
  animation: dot 1.1s infinite;
}

.dots i:nth-child(2) {
  animation-delay: 0.18s;
}

.dots i:nth-child(3) {
  animation-delay: 0.36s;
}

@keyframes dot {
  0%,
  60%,
  100% {
    opacity: 0.35;
  }

  30% {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dots i {
    animation: none;
  }
}
</style>
