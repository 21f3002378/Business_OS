<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { getAttendance, setAttendance } from '@/api/people.js'

/** Present or absent today: my own day, and for the one above also the people below. */

const props = defineProps({ companyId: { type: String, required: true } })

const KINDS = [
  { key: 'present', label: 'Present' },
  { key: 'half_day', label: 'Half day' },
  { key: 'absent', label: 'Absent' },
  { key: 'leave', label: 'On leave' },
]

const data = ref(null)
const error = ref('')
const busy = ref('')

const mine = computed(() => data.value?.people.find((each) => each.member_id === data.value.me))
const others = computed(() => data.value?.people.filter((each) => each.member_id !== data.value.me) ?? [])

async function load() {
  try {
    data.value = await getAttendance(props.companyId)
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.companyId, load, { immediate: true })

async function set(person, kind) {
  if (busy.value) return
  busy.value = person.member_id
  try {
    data.value = await setAttendance(props.companyId, person.member_id, kind)
    error.value = ''
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section
    v-if="data && data.people.length"
    aria-label="Present and absent today"
  >
    <h2>Today</h2>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div
      v-if="mine"
      class="who"
    >
      <strong>You</strong>
      <div
        class="buttons"
        role="group"
        aria-label="Your day"
      >
        <Button
          v-for="kind in KINDS"
          :key="kind.key"
          type="button"
          :label="kind.label"
          size="small"
          :severity="mine.kind === kind.key ? 'primary' : 'secondary'"
          :outlined="mine.kind !== kind.key"
          :aria-pressed="mine.kind === kind.key"
          :disabled="Boolean(busy)"
          @click="set(mine, kind.key)"
        />
      </div>
    </div>
    <ul
      v-if="others.length"
      class="plain"
    >
      <li
        v-for="person in others"
        :key="person.member_id"
        class="who"
      >
        <strong>{{ person.name }}</strong>
        <span class="muted">{{ person.title }}</span>
        <div
          class="buttons"
          role="group"
          :aria-label="`Day of ${person.name}`"
        >
          <Button
            v-for="kind in KINDS"
            :key="kind.key"
            type="button"
            :label="kind.label"
            size="small"
            :severity="person.kind === kind.key ? 'primary' : 'secondary'"
            :outlined="person.kind !== kind.key"
            :aria-pressed="person.kind === kind.key"
            :disabled="Boolean(busy)"
            @click="set(person, kind.key)"
          />
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.who {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  padding: 0.5rem 0;
}
</style>
