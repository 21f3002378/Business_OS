<script setup>
import { computed } from 'vue'

import { monthLabel } from '@/lib/social.js'
import { useSessionStore } from '@/stores/session.js'
import { useSocialStore } from '@/stores/social.js'

/** This month or the next: the two months the owner may plan and see. */

const emit = defineEmits(['problem'])

const social = useSocialStore()
const session = useSessionStore()
const language = computed(() => session.user?.language ?? 'en')

async function pick(month) {
  if (month === social.month) return
  try {
    await social.showMonth(month)
  } catch (error) {
    emit('problem', error.message)
  }
}
</script>

<template>
  <div
    v-if="social.months.length"
    class="month-pick"
    role="group"
    aria-label="Month"
  >
    <button
      v-for="month in social.months"
      :key="month"
      type="button"
      :aria-pressed="month === social.month"
      @click="pick(month)"
    >
      {{ monthLabel(month, language) }}
    </button>
  </div>
</template>

<style scoped>
.month-pick {
  display: inline-flex;
  padding: 0.2rem;
  border-radius: 2rem;
  background: var(--p-surface-100, #f1f1f1);
}
button {
  border: 0;
  background: none;
  padding: 0.4rem 0.9rem;
  border-radius: 2rem;
  font: inherit;
  font-size: 0.9rem;
  cursor: pointer;
  color: var(--p-text-muted-color);
}
button[aria-pressed='true'] {
  background: var(--p-content-background, #fff);
  color: var(--p-text-color);
  font-weight: 600;
  box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
}
button:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
</style>
