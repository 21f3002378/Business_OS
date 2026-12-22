<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref, useId } from 'vue'

import { moneyCameIn } from '@/api/ledger.js'
import { formatMoney } from '@/lib/format.js'
import { newRequestId, today } from '@/lib/forms.js'

/** One bill, and the owner notes what was paid of it: all, or a part. */

const props = defineProps({
  companyId: { type: String, required: true },
  billId: { type: String, required: true },
  openMinor: { type: Number, required: true },
  currency: { type: String, default: 'INR' },
  /** For people who hear the page, for example "Invoice 3 of Green Leaf Cafe" */
  what: { type: String, required: true },
})

const emit = defineEmits(['paid'])

const amountId = useId()
const dayId = useId()
const wayId = useId()

const writing = ref(false)
/** In whole rupees (or another currency's main unit). */
const amount = ref(null)
const day = ref('')
const paidBy = ref('')
const WAYS = [
  ['', 'Not said'],
  ['cash', 'Cash'],
  ['bank', 'Bank'],
  ['upi', 'UPI'],
  ['card', 'Card'],
  ['other', 'Other'],
]
const sending = ref(false)
const error = ref('')
/** One form, one payment: a second click sends the same mark. */
let requestId = null

function start() {
  amount.value = props.openMinor / 100
  day.value = today()
  requestId = newRequestId()
  error.value = ''
  writing.value = true
}

async function save() {
  if (sending.value) return
  if (!amount.value || !day.value) {
    error.value = 'Say how much came in, and when.'
    return
  }
  const amountMinor = Math.round(amount.value * 100)
  if (amountMinor > props.openMinor) {
    error.value = `Only ${formatMoney(props.openMinor, props.currency)} of this is still open.`
    return
  }
  sending.value = true
  error.value = ''
  try {
    const entry = await moneyCameIn(props.companyId, props.billId, {
      amount_minor: amountMinor,
      on: day.value,
      request_id: requestId,
      paid_by: paidBy.value || null,
    })
    writing.value = false
    emit('paid', entry)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <Button
    v-if="!writing"
    label="Money came in"
    :aria-label="`Money came in: ${what}`"
    severity="secondary"
    outlined
    size="small"
    @click="start"
  />
  <form
    v-else
    class="paid"
    @submit.prevent="save"
  >
    <div class="field">
      <label :for="amountId">How much?</label>
      <InputNumber
        v-model="amount"
        :input-id="amountId"
        mode="currency"
        :currency="currency"
        locale="en-IN"
        :min="0"
        :max-fraction-digits="2"
        :min-fraction-digits="0"
        size="small"
      />
    </div>
    <div class="field">
      <label :for="dayId">When?</label>
      <InputText
        :id="dayId"
        v-model="day"
        type="date"
        :max="today()"
        size="small"
      />
    </div>
    <div class="field">
      <label :for="wayId">How did it come?</label>
      <select
        :id="wayId"
        v-model="paidBy"
      >
        <option
          v-for="[value, label] in WAYS"
          :key="value"
          :value="value"
        >
          {{ label }}
        </option>
      </select>
    </div>
    <div class="buttons">
      <Button
        type="submit"
        label="Save"
        size="small"
        :loading="sending"
      />
      <Button
        type="button"
        label="Back"
        severity="secondary"
        text
        size="small"
        :disabled="sending"
        @click="writing = false"
      />
    </div>
    <Message
      v-if="error"
      severity="error"
      class="error"
    >
      {{ error }}
    </Message>
  </form>
</template>

<style scoped>
.paid {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.75rem;
}

/* A date field is a little taller by itself */
.paid :deep(input) {
  height: 2.125rem;
}

.error {
  flex-basis: 100%;
}
</style>
