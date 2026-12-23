<script setup>
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LoadError from '@/components/common/LoadError.vue'
import MaterialList from '@/components/social/MaterialList.vue'
import MonthPlan from '@/components/social/MonthPlan.vue'
import PostCalendar from '@/components/social/PostCalendar.vue'
import SocialSettings from '@/components/social/SocialSettings.vue'
import { useSessionStore } from '@/stores/session.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * **Posts** (S46-11, D292): the social media team's page, for the owner only. Zoya plans, Nikhil
 * writes, the owner posts: the app never posts by itself (D103).
 */

/**
 * The tabs in their order. `component: null` is a tab whose page comes with the second pass,
 * once its routes exist (S46-09 the week's pack, S46-10 the exports): it is not shown until then.
 */
const TABS = [
  // Second pass: WeekPack.vue with PostCard.vue (S46-09), the first tab once it exists
  { key: 'week', label: 'This week', component: null },
  { key: 'plan', label: 'Plan', component: MonthPlan },
  { key: 'calendar', label: 'Calendar', component: PostCalendar },
  { key: 'material', label: 'What Zoya may use', component: MaterialList },
  // Second pass: ExportUpload.vue and WhatWorked.vue (S46-10)
  { key: 'numbers', label: 'Numbers', component: null },
  { key: 'settings', label: 'Settings', component: SocialSettings },
]

const session = useSessionStore()
const social = useSocialStore()
const route = useRoute()
const router = useRouter()

const companyId = computed(() => session.currentCompanyId)

watch(
  companyId,
  (id) => {
    if (id && session.isOwner) social.load(id)
  },
  { immediate: true },
)

/**
 * While nothing is set, Settings comes first: the plan needs it. Decided when the page loads, so
 * the first Save does not move the tabs under the owner's hand.
 */
const settingsFirst = ref(false)
watch(
  () => social.loaded,
  (loaded) => {
    if (loaded) settingsFirst.value = !social.hasSettings
  },
  { immediate: true },
)

const tabs = computed(() => {
  const built = TABS.filter((each) => each.component)
  if (!settingsFirst.value) return built
  const first = built.filter((each) => each.key === 'settings')
  return [...first, ...built.filter((each) => each.key !== 'settings')]
})

const tab = computed(() => {
  const asked = String(route.query.tab ?? '')
  return tabs.value.some((each) => each.key === asked) ? asked : tabs.value[0].key
})

function choose(key) {
  if (key === tab.value) return
  router.replace({ query: { ...route.query, tab: key } })
}

/** After the first Save, the owner allows the work Zoya may use. */
function saved({ first }) {
  if (first) choose('material')
}

const retry = () => social.load(companyId.value)
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Your posts</h1>
        <p class="muted">
          Zoya plans your posts, Nikhil writes them, and you post them yourself.
        </p>
      </div>
    </header>

    <LoadError
      v-if="social.error && !social.loaded"
      :message="social.error.message"
      @retry="retry"
    />
    <p
      v-else-if="!social.loaded"
      class="muted"
    >
      Loading...
    </p>

    <Tabs
      v-else
      :value="tab"
      scrollable
      @update:value="choose"
    >
      <TabList>
        <Tab
          v-for="each in tabs"
          :key="each.key"
          :value="each.key"
        >
          {{ each.label }}
        </Tab>
      </TabList>
      <TabPanels>
        <TabPanel
          v-for="each in tabs"
          :key="each.key"
          :value="each.key"
        >
          <component
            :is="each.component"
            v-if="tab === each.key"
            @saved="saved"
            @go="choose"
          />
        </TabPanel>
      </TabPanels>
    </Tabs>
  </section>
</template>

<style scoped>
:deep(.p-tabpanels) {
  padding: 1.25rem 0 0;
  background: transparent;
}
:deep(.p-tab) {
  white-space: nowrap;
}
</style>
