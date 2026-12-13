<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import Message from 'primevue/message'
import { ref, watch } from 'vue'

import { fillWithMadeUpRecords, getMadeUpRecords } from '@/api/builder.js'

/** A described sample company is empty: nobody has anything to do before there are records. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['asked'])

const possible = ref(false)
const asked = ref(false)
const sending = ref(false)
const error = ref('')

watch(
  () => props.companyId,
  async (companyId) => {
    possible.value = false
    asked.value = false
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

async function fill() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  const companyId = props.companyId
  try {
    const task = await fillWithMadeUpRecords(companyId)
    if (companyId !== props.companyId) return
    asked.value = true
    emit('asked', task)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Message
    v-if="asked"
    severity="success"
  >
    The made-up records are being written. Then your team starts with its first reports.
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
