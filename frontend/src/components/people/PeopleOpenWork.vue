<script setup>
import { ref, watch } from 'vue'

import { getWorkOf, listPeople } from '@/api/people.js'
import WorkCard from '@/components/people/WorkCard.vue'

/**
 * The open work of people, with the steps that this user may take: start, hand in, accept,
 * send back, take back. For one person (their desk) or for everybody (Home). The steps are
 * those of Control, This company, People: the rules stay on the server (S29-08).
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** Only this person's work; without it, everybody's. */
  memberId: { type: String, default: null },
})

const items = ref([])
const OPEN = (work) => !['done', 'cancelled'].includes(work.status)

async function load() {
  try {
    const ids = props.memberId
      ? [props.memberId]
      : (await listPeople(props.companyId)).people.map((person) => person.id)
    const found = []
    for (const id of ids) found.push(...(await getWorkOf(props.companyId, id)).filter(OPEN))
    items.value = found
  } catch {
    // What this user may not see is simply not shown
    items.value = []
  }
}
watch(() => [props.companyId, props.memberId], load, { immediate: true })
</script>

<template>
  <section
    v-if="items.length"
    class="people-work"
    aria-labelledby="people-work-title"
  >
    <h2 id="people-work-title">
      {{ memberId ? 'Their open work' : 'Work of people' }}
    </h2>
    <ul class="plain">
      <WorkCard
        v-for="item in items"
        :key="item.id"
        :company-id="companyId"
        :work="item"
        :show-person="!memberId"
        @changed="load"
      />
    </ul>
  </section>
</template>

<style scoped>
.people-work {
  margin: 1rem 0;
}
.plain {
  display: grid;
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
</style>
