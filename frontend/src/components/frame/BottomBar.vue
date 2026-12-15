<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import { forPhone, isHere, menuOf } from '@/lib/menu.js'
import { useSessionStore } from '@/stores/session.js'

/** On a phone the menu stands at the bottom, where the thumb is (decision D100). */

defineProps({
  open: { type: Boolean, default: false },
})

const emit = defineEmits(['account'])

const session = useSessionStore()
const route = useRoute()
const entries = computed(() => forPhone(menuOf(session)).bar)
</script>

<template>
  <nav
    class="bottom-bar"
    aria-label="Main, at the bottom"
  >
    <RouterLink
      v-for="entry in entries"
      :key="entry.name"
      :to="{ name: entry.name }"
      :class="{ here: isHere(route, entry.name) }"
    >
      <AppIcon :name="entry.icon" />
      {{ entry.label }}
    </RouterLink>
    <button
      type="button"
      data-opens-account
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="emit('account')"
    >
      <AppIcon name="menu" />
      Menu
    </button>
  </nav>
</template>

<style scoped>
.bottom-bar {
  display: none;
}

@media (max-width: 47.99rem) {
  .bottom-bar {
    position: fixed;
    z-index: 25;
    right: 0;
    bottom: 0;
    left: 0;
    display: grid;
    grid-auto-columns: 1fr;
    grid-auto-flow: column;
    height: var(--bottom-bar);
    padding-bottom: env(safe-area-inset-bottom, 0);
    border-top: 1px solid var(--p-content-border-color);
    background: var(--p-content-background);
  }

  a,
  button {
    display: grid;
    justify-items: center;
    align-content: center;
    gap: 2px;
    border: 0;
    background: none;
    color: var(--p-text-muted-color);
    font: inherit;
    font-size: 0.8125rem;
    font-weight: 550;
    text-decoration: none;
  }

  a.here {
    color: var(--p-primary-700);
    font-weight: 700;
  }
}
</style>
