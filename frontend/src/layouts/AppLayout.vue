<script setup>
import { computed, ref, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'

import AccountMenu from '@/components/frame/AccountMenu.vue'
import BottomBar from '@/components/frame/BottomBar.vue'
import TopBar from '@/components/frame/TopBar.vue'
import SampleBanner from '@/components/SampleBanner.vue'
import TaskDrawer from '@/components/TaskDrawer.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useStream } from '@/composables/useStream.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const router = useRouter()
const route = useRoute()
const { openTaskId, openTask, closeTask } = useOpenTask()
useStream()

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

/** A page that fills the screen by itself, like the office, has no room below it. */
const fills = computed(() => Boolean(route.meta.fills))
</script>

<template>
  <div
    class="app"
    :class="{ 'app-fills': fills }"
  >
    <TopBar
      :open="accountOpen"
      @account="toggleAccount"
    />

    <SampleBanner v-if="session.currentMembership?.is_sample && !route.meta.otherCompany" />

    <main>
      <RouterView />
    </main>

    <BottomBar
      v-if="session.currentCompanyId"
      :open="accountOpen"
      @account="toggleAccount"
    />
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

.app-fills {
  height: 100dvh;
}

@media (max-width: 47.99rem) {
  main {
    padding-bottom: var(--bottom-bar);
  }
}
</style>
