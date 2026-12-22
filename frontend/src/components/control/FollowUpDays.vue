<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref, useId, watch } from 'vue'

import { getFollowUpDays, putFollowUpDays } from '@/api/use.js'

/** After how many days without an answer the owner is asked to write to the client. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const text = ref('')
const note = ref('')
const error = ref('')
const busy = ref(false)

watch(
  () => props.companyId,
  async (companyId) => {
    try {
      text.value = String((await getFollowUpDays(companyId)).days)
    } catch (e) {
      error.value = e.message
    }
  },
  { immediate: true },
)

async function save() {
  note.value = ''
  error.value = ''
  const days = Number(String(text.value).trim())
  if (!Number.isInteger(days) || days < 1 || days > 60) {
    error.value = 'Choose a number from 1 to 60.'
    return
  }
  busy.value = true
  try {
    const found = await putFollowUpDays(props.companyId, days)
    note.value =
      found.days === 1
        ? 'Saved. You are asked after 1 day without an answer.'
        : `Saved. You are asked after ${found.days} days without an answer.`
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section
    class="panel"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      Quotes without an answer
    </h2>
    <p class="muted">
      When a client has not answered a quote for this long, you are asked to write to them.
    </p>
    <form
      class="row"
      @submit.prevent="save"
    >
      <label :for="`${id}-days`">Days</label>
      <input
        :id="`${id}-days`"
        v-model="text"
        inputmode="numeric"
        autocomplete="off"
      >
      <Button
        type="submit"
        label="Save"
        size="small"
        :loading="busy"
      />
    </form>
    <p
      v-if="note"
      role="status"
    >
      {{ note }}
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
