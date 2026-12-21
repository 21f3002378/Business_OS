<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import Message from 'primevue/message'
import { ref } from 'vue'

import { markSeen } from '@/api/approvals.js'
import { formatMoment } from '@/lib/format.js'
import { useOrgStore } from '@/stores/org.js'

/** What employees did without asking, as a rule of the owner allows, until the owner saw it. */

const props = defineProps({
  companyId: { type: String, required: true },
  done: {
    type: /** @type {import('vue').PropType<import('@/api/approvals.js').Approval[]>} */ (Array),
    required: true,
  },
})

const emit = defineEmits(['open', 'seen'])

const org = useOrgStore()

const sending = ref(false)
const error = ref('')

async function seen() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  try {
    // Only what is on the screen: something new can be done in this moment
    await markSeen(
      props.companyId,
      props.done.map(({ id }) => id),
    )
    emit('seen')
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Card class="told">
    <template #title>
      <h2>Done without asking you</h2>
    </template>
    <template #content>
      <ul>
        <li
          v-for="one in done"
          :key="one.id"
        >
          <button
            type="button"
            class="link-button"
            @click="emit('open', one.task_id)"
          >
            {{ one.outcome?.headline ?? one.summary }}
          </button>
          <small class="muted">
            {{ org.nameOf(one.requested_by_id) }}, {{ formatMoment(one.decided_at) }}
          </small>
        </li>
      </ul>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <Button
        label="I have seen this"
        size="small"
        severity="secondary"
        outlined
        :loading="sending"
        @click="seen"
      />
    </template>
  </Card>
</template>

<style scoped>
ul {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin: 0 0 1rem;
  padding: 0;
  list-style: none;
}

li {
  overflow-wrap: anywhere;
}

.link-button {
  text-align: left;
}

small {
  display: block;
}
</style>
