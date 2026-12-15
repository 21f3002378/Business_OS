<script setup>
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import { forPhone, isHere, menuOf } from '@/lib/menu.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/** On a phone the menu stands at the bottom, where the thumb is (decision D100). */

const props = defineProps({
  open: { type: Boolean, default: false },
  /** The owner may ask: the button for it stands in the middle (decision D100). */
  talk: { type: Boolean, default: false },
})

const emit = defineEmits(['account'])

const session = useSessionStore()
const route = useRoute()
const talking = useTalkStore()
const entries = computed(() => forPhone(menuOf(session)).bar)
const org = useOrgStore()
/** Who the owner asks. Their name is known once the team was loaded. */
const head = computed(() =>
  org.graph?.company_id === session.currentCompanyId ? (org.head?.display_name ?? 'Ask') : 'Ask',
)
/** Two pages before the button and the rest after it. */
const parts = computed(() =>
  props.talk ? [entries.value.slice(0, 2), entries.value.slice(2)] : [entries.value, []],
)
</script>

<template>
  <nav
    class="bottom-bar"
    aria-label="Main, at the bottom"
  >
    <RouterLink
      v-for="entry in parts[0]"
      :key="entry.name"
      :to="{ name: entry.name }"
      :class="{ here: isHere(route, entry.name) && !(props.talk && talking.open) }"
      @click="talking.open = false"
    >
      <AppIcon :name="entry.icon" />
      {{ entry.label }}
    </RouterLink>
    <button
      v-if="props.talk"
      type="button"
      class="ask"
      :class="{ here: talking.open }"
      :aria-expanded="talking.open"
      @click="talking.open = !talking.open"
    >
      <AppIcon name="talk" />
      {{ head }}
    </button>
    <RouterLink
      v-for="entry in parts[1]"
      :key="entry.name"
      :to="{ name: entry.name }"
      :class="{ here: isHere(route, entry.name) && !(props.talk && talking.open) }"
      @click="talking.open = false"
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

  .ask {
    color: var(--p-primary-700);
    font-weight: 700;
  }

  button.here {
    background: var(--p-primary-50);
  }

  a.here {
    color: var(--p-primary-700);
    font-weight: 700;
  }
}
</style>
