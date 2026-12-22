<script setup>
import { RouterLink } from 'vue-router'
import ListReminders from '@/components/home/ListReminders.vue'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { getMyWork } from '@/api/people.js'
import AttendanceToday from '@/components/people/AttendanceToday.vue'
import WorkCard from '@/components/people/WorkCard.vue'
import { t } from '@/lib/i18n.js'
import { useSessionStore } from '@/stores/session.js'

/** What I was given to do, and what people handed in to me to check. */

const session = useSessionStore()
const data = ref(null)
const error = ref('')

async function load() {
  try {
    data.value = await getMyWork(session.currentCompanyId)
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}
watch(() => session.currentCompanyId, load, { immediate: true })

const open = computed(() =>
  (data.value?.mine ?? []).filter((w) => !['done', 'cancelled'].includes(w.status)),
)
const finished = computed(() =>
  (data.value?.mine ?? []).filter((w) => ['done', 'cancelled'].includes(w.status)).slice(0, 5),
)
</script>

<template>
  <section class="page page-narrow">
    <header>
      <h1>{{ t('work.title') }}</h1>
      <p class="muted">
        {{ t('work.sub') }}
      </p>
    </header>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <AttendanceToday :company-id="session.currentCompanyId" />
    <ListReminders />
    <p>
      <RouterLink
        to="/lists"
        class="link-button"
      >
        Lists
      </RouterLink>
    </p>
    <section v-if="data?.to_check.length">
      <h2>{{ t('work.to_check') }}</h2>
      <ul class="plain">
        <WorkCard
          v-for="work in data.to_check"
          :key="work.id"
          :company-id="session.currentCompanyId"
          :work="work"
          show-person
          @changed="load"
        />
      </ul>
    </section>
    <section>
      <h2>{{ t('work.to_do') }}</h2>
      <p
        v-if="data && !open.length"
        class="muted"
      >
        {{ t('work.nothing') }}
      </p>
      <ul class="plain">
        <WorkCard
          v-for="work in open"
          :key="work.id"
          :company-id="session.currentCompanyId"
          :work="work"
          @changed="load"
        />
      </ul>
    </section>
    <section v-if="finished.length">
      <h2>{{ t('work.done_lately') }}</h2>
      <ul class="plain">
        <WorkCard
          v-for="work in finished"
          :key="work.id"
          :company-id="session.currentCompanyId"
          :work="work"
        />
      </ul>
    </section>
  </section>
</template>

<style scoped>
.plain {
  padding: 0;
  margin: 0;
}
</style>
