<script setup>
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'

import AppIcon from '@/components/frame/AppIcon.vue'
import AccountMenu from '@/components/frame/AccountMenu.vue'
import BottomBar from '@/components/frame/BottomBar.vue'
import TopBar from '@/components/frame/TopBar.vue'
import SampleBanner from '@/components/frame/SampleBanner.vue'
import TaskDrawer from '@/components/home/TaskDrawer.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useStream } from '@/composables/useStream.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { coversThePage, useTalkStore } from '@/stores/talk.js'

/** Loaded when it is first opened, so that a page does not wait for it. */
const TalkWindow = defineAsyncComponent(() => import('@/components/talk/TalkWindow.vue'))

const session = useSessionStore()
const router = useRouter()
const route = useRoute()
const { openTaskId, openTask, closeTask } = useOpenTask()
useStream()

const talk = useTalkStore()
const org = useOrgStore()
const headName = computed(() =>
  org.graph?.company_id === session.currentCompanyId ? org.head?.display_name : null,
)
// The button says the head's name on every page, not "your CEO" where no page loaded the team
// (review 3)
watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (companyId) org.load(companyId)
  },
  { immediate: true },
)

/** Only the owner talks to the head of the company (decision D43). */
const mayTalk = computed(
  () => session.isOwner && Boolean(session.currentCompanyId) && !route.meta.otherCompany,
)
const talking = computed(() => mayTalk.value && talk.open)

const accountOpen = ref(false)
const toggleAccount = () => (accountOpen.value = !accountOpen.value)

// The user can switch to a company where the page on screen is not for them
watch(
  () => session.currentCompanyId,
  () => {
    if (!session.mayOpen(route.meta)) router.replace({ name: 'home' })
    // A task belongs to the company that was on screen
    else if (openTaskId.value) closeTask()
  },
)

// Another page, on a screen where the window lies over it: the window closes (a task or a
// member opening in the same page changes only the query and keeps it)
watch(
  () => route.path,
  () => {
    if (talk.open && coversThePage()) talk.open = false
  },
)

/** A page that fills the screen by itself, like the office, has no room below it. */
const fills = computed(() => Boolean(route.meta.fills))
</script>

<template>
  <div
    class="app"
    :class="{ 'app-fills': fills, 'app-talking': talking }"
  >
    <TopBar
      :open="accountOpen"
      @account="toggleAccount"
    />

    <SampleBanner v-if="session.currentMembership?.is_sample && !route.meta.otherCompany" />

    <p
      v-if="session.notice"
      class="notice"
      role="status"
    >
      {{ session.notice }}
    </p>
    <main>
      <RouterView />
    </main>

    <BottomBar
      v-if="session.currentCompanyId"
      :open="accountOpen"
      :talk="mayTalk"
      @account="toggleAccount"
    />
    <button
      v-if="mayTalk && !talking"
      type="button"
      class="talk-button"
      @click="talk.open = true"
    >
      <AppIcon name="talk" />
      <span>Ask {{ headName ?? 'your CEO' }}</span>
    </button>
    <TalkWindow v-if="talking" />
    <AccountMenu
      v-if="accountOpen"
      @close="accountOpen = false"
    />

    <TaskDrawer
      v-if="session.currentCompanyId"
      :company-id="session.currentCompanyId"
      :task-id="openTaskId"
      @close="closeTask"
      @open="openTask"
    />
  </div>
</template>

<style scoped>
.notice {
  margin: 0;
  padding: 0.5rem 1rem;
  background: #fff3cd;
  color: #4a3b00;
  text-align: center;
}

.app {
  display: flex;
  flex-direction: column;
  min-height: 100dvh;
}

main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-height: 0;
}

/* Room below, so that the last button of a page can be scrolled above the round Ask button */
@media (min-width: 48rem) {
  .app:not(.app-fills) main {
    padding-bottom: 5rem;
  }
}

.app-fills {
  height: 100dvh;
}

.talk-button {
  position: fixed;
  z-index: 22;
  right: 1.25rem;
  bottom: 1.25rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.75rem 1.125rem;
  border: 0;
  border-radius: 999px;
  background: var(--p-primary-700);
  color: #fff;
  font: inherit;
  font-weight: 650;
  box-shadow: 0 8px 24px rgb(11 42 30 / 25%);
  cursor: pointer;
}

/* On a wide screen the page moves aside, so that both can be used */
@media (min-width: 80rem) {
  .app-talking main {
    padding-right: 26rem;
  }
}

/* A round button that does not cover the page; the words show on hover or focus */
.talk-button span {
  max-width: 0;
  overflow: hidden;
  white-space: nowrap;
  transition: max-width 0.2s;
}

.talk-button:hover span,
.talk-button:focus-visible span {
  max-width: 14rem;
}

.talk-button {
  gap: 0;
}

.talk-button:hover,
.talk-button:focus-visible {
  gap: 0.5rem;
}

@media (max-width: 47.99rem) {
  /* It stands in the middle of the bar at the bottom */
  .talk-button {
    display: none;
  }

  main {
    padding-bottom: var(--bottom-bar);
  }
}
</style>
