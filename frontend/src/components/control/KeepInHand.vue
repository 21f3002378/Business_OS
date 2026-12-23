<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref, useId, watch } from 'vue'

import { getKeepInHand, setKeepInHand } from '@/api/control.js'
import { formatMoney } from '@/lib/format.js'
import { toPaise } from '@/lib/writing.js'

/** The amount that always stays in hand. Orders that would use it are asked, whatever the rules. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const saved = ref(0)
const currency = ref('INR')
const text = ref('')
const note = ref('')
const error = ref('')
const busy = ref(false)

watch(
  () => props.companyId,
  async (companyId) => {
    try {
      const found = await getKeepInHand(companyId)
      saved.value = found.amount_minor
      currency.value = found.currency
      text.value = found.amount_minor ? String(found.amount_minor / 100) : ''
    } catch (e) {
      error.value = e.message
    }
  },
  { immediate: true },
)

async function save() {
  const paise = text.value.trim() ? toPaise(text.value) : 0
  if (paise === null) {
    error.value = 'Write an amount in rupees, for example 30000.'
    return
  }
  busy.value = true
  error.value = ''
  note.value = ''
  try {
    const found = await setKeepInHand(props.companyId, paise)
    saved.value = found.amount_minor
    note.value = found.amount_minor
      ? `Saved. ${formatMoney(found.amount_minor, currency.value)} stays in hand.`
      : 'Saved. Nothing is kept aside.'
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
      Money to keep in hand
    </h2>
    <p class="muted">
      Orders that would leave less than this are always asked, whatever your rules allow. Leave it
      empty to keep nothing aside.
    </p>
    <form
      class="row"
      @submit.prevent="save"
    >
      <label :for="`${id}-amount`">Amount (₹)</label>
      <input
        :id="`${id}-amount`"
        v-model="text"
        inputmode="decimal"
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
.panel {
  padding: 1rem;
}

.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
