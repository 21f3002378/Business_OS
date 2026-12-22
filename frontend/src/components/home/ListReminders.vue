<script setup>
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getReminders } from '@/api/lists.js'
import { useSessionStore } from '@/stores/session.js'

/** Lines of lists whose date has come near. Draws nothing when there are none. */

const session = useSessionStore()
const reminders = ref([])

watch(
  () => session.currentCompanyId,
  async (companyId) => {
    reminders.value = []
    if (!companyId) return
    try {
      const found = await getReminders(companyId)
      if (companyId === session.currentCompanyId) reminders.value = found?.reminders ?? []
    } catch {
      // A hint only: the lists themselves are one tap away
    }
  },
  { immediate: true },
)
</script>

<template>
  <section
    v-if="reminders.length"
    class="panel reminders"
    aria-labelledby="list-reminders-title"
  >
    <h2 id="list-reminders-title">
      From your lists
    </h2>
    <ul>
      <li
        v-for="each in reminders"
        :key="`${each.row_id}-${each.day}`"
      >
        <RouterLink
          :to="`/lists/${each.list_id}`"
          data-own-words
        >
          {{ each.what }}: {{ each.label }}, {{ each.day }}
        </RouterLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.reminders {
  padding: 0.75rem 1rem;
}
h2 {
  margin: 0 0 0.375rem;
  font-size: 1rem;
}
ul {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  margin: 0;
  padding-left: 1.125rem;
}
</style>
