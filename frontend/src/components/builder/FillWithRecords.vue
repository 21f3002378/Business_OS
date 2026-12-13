<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import Message from 'primevue/message'
import { computed, ref, shallowRef, watch } from 'vue'

import { fillWithMadeUpRecords, getMadeUpRecords } from '@/api/builder.js'
import { getTask } from '@/api/tasks.js'
import { useFollowing } from '@/composables/useFollowing.js'
import { isMoving } from '@/lib/tasks.js'

/** A described sample company is empty: nobody has anything to do before there are records. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['asked'])

const possible = ref(false)
/** The work of writing them. @type {import('vue').ShallowRef<import('@/api/tasks.js').Task | null>} */
const task = shallowRef(null)
const writing = computed(() => task.value !== null && isMoving(task.value))
const sending = ref(false)
const error = ref('')

watch(
  () => props.companyId,
  async (companyId) => {
    possible.value = false
    task.value = null
    error.value = ''
    try {
      const answer = await getMadeUpRecords(companyId)
      if (companyId === props.companyId) possible.value = answer.possible
    } catch {
      // Only an offer: without an answer it is not made
    }
  },
  { immediate: true },
)

async function look() {
  const { companyId } = props
  try {
    const now = await getTask(companyId, task.value.id)
    if (companyId === props.companyId) task.value = now
  } catch {
    // The next look may work again
  }
}
const OFTEN = 2_000
useFollowing(
  look,
  () => OFTEN,
  () => writing.value,
)

async function fill() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  const companyId = props.companyId
  try {
    const asked = await fillWithMadeUpRecords(companyId)
    if (companyId !== props.companyId) return
    task.value = asked
    possible.value = false
    emit('asked')
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Message
    v-if="writing"
    severity="info"
  >
    The made-up records are being written. Then your team starts with its first reports.
  </Message>
  <Message
    v-else-if="task?.status_reason"
    severity="warn"
  >
    The made-up records could not be written. {{ task.status_reason }}
  </Message>
  <Card v-else-if="possible">
    <template #title>
      <h2>Your company is ready, and still empty</h2>
    </template>
    <template #content>
      <div class="section">
        <p>
          Your team has nothing to work on before there are records. Because this is a sample
          company, we can write customers, sales and costs of the last 60 days for you, and stock if
          you keep any. All of it is made up.
        </p>
        <Message
          v-if="error"
          severity="error"
        >
          {{ error }}
        </Message>
        <div>
          <Button
            label="Fill it with made-up records"
            :loading="sending"
            @click="fill"
          />
        </div>
      </div>
    </template>
  </Card>
</template>
