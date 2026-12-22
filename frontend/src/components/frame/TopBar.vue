<script setup>
import { computed, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import AppIcon from '@/components/frame/AppIcon.vue'
import BrandMark from '@/components/frame/BrandMark.vue'
import { isHere, menuOf } from '@/lib/menu.js'
import { useCreditsStore } from '@/stores/credits.js'
import { useSessionStore } from '@/stores/session.js'

defineProps({
  /** Whether the account menu is open. */
  open: { type: Boolean, default: false },
})

const emit = defineEmits(['account'])

const session = useSessionStore()
const route = useRoute()
const entries = computed(() => (session.currentCompanyId ? menuOf(session) : []))
const credits = useCreditsStore()
watch(
  () => [session.currentCompanyId, session.isOwner],
  ([companyId, owner]) => {
    if (companyId && owner) credits.load(companyId)
  },
  { immediate: true },
)
const name = computed(() => session.currentMembership?.company_name ?? 'BusinessOS')
</script>

<template>
  <header class="top-bar">
    <button
      type="button"
      class="top-company"
      data-opens-account
      aria-haspopup="dialog"
      :aria-expanded="open"
      @click="emit('account')"
    >
      <BrandMark :size="32" />
      <span
        class="top-company-name"
        data-own-words
      >{{ name }}</span>
      <span
        class="caret"
        aria-hidden="true"
      >▾</span>
    </button>

    <nav
      v-if="entries.length"
      class="app-nav"
      aria-label="Main"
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
    </nav>
    <RouterLink
      v-if="session.isOwner && credits.state?.on"
      class="credits-chip"
      :class="{ low: credits.state.low || credits.state.credits_left <= 0 }"
      :to="{ name: 'wallet' }"
    >
      {{ credits.state.credits_left }} credits
    </RouterLink>
  </header>
</template>

<style scoped>
.credits-chip {
  margin-left: auto;
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  background: rgb(255 255 255 / 12%);
  color: #fff;
  font-size: 0.875rem;
  text-decoration: none;
}

.credits-chip.low {
  background: #f5b942;
  color: #1f1500;
}

.top-bar {
  position: sticky;
  z-index: 20;
  top: 0;
  display: flex;
  align-items: center;
  gap: 1.25rem;
  height: 3.5rem;
  padding: 0 1rem;
  background: var(--frame-dark);
  color: #fff;
}

.top-company {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  min-width: 0;
  padding: 0.25rem 0.5rem 0.25rem 0;
  border: 0;
  border-radius: 10px;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 650;
  cursor: pointer;
}

.top-company-name {
  overflow: hidden;
  max-width: 18rem;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.caret {
  opacity: 0.7;
}

.app-nav {
  display: flex;
  gap: 0.25rem;
  min-width: 0;
}

.app-nav a {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  height: 2.5rem;
  padding: 0 0.75rem;
  border-radius: 10px;
  color: #cfe3d9;
  font-weight: 550;
  text-decoration: none;
  white-space: nowrap;
}

.app-nav a:hover {
  background: rgb(255 255 255 / 10%);
}

.app-nav a.here {
  background: #fff;
  color: var(--frame-dark);
}

.top-company:focus-visible,
.app-nav a:focus-visible {
  outline: 3px solid #37b98c;
  outline-offset: 1px;
}

/* A narrow laptop: the words stay, the drawings go */
@media (max-width: 75rem) {
  .app-nav :deep(.app-icon) {
    display: none;
  }

  .top-company-name {
    max-width: 11rem;
  }
}

@media (max-width: 47.99rem) {
  .top-bar {
    height: 3rem;
  }

  .app-nav {
    display: none;
  }

  .top-company-name {
    max-width: 70vw;
  }
}
</style>
