<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { onMounted, ref, useId } from 'vue'

import {
  addRepeatingBill,
  changeRepeatingBill,
  listCustomers,
  listRepeatingBills,
} from '@/api/clientWork.js'
import { formatMoney } from '@/lib/format.js'

/**
 * Bills that repeat each month, for example a monthly care plan. The owner adds one, and can
 * pause, resume or end it. Each month a bill is prepared on its day and waits for the owner's yes.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  currency: { type: String, default: 'INR' },
})

const clientId = useId()
const titleId = useId()
const amountId = useId()
const dayId = useId()

const bills = ref(/** @type {import('@/api/clientWork.js').RepeatingBill[]} */ ([]))
const customers = ref(/** @type {{ id: string, name: string }[]} */ ([]))
const error = ref('')
const adding = ref(false)
const sending = ref(false)
const contactId = ref('')
const title = ref('')
/** In whole rupees (or another currency's main unit). */
const amount = ref(null)
const day = ref(1)

async function load() {
  try {
    bills.value = (await listRepeatingBills(props.companyId)).bills
  } catch (e) {
    error.value = e.message
  }
}

async function start() {
  error.value = ''
  contactId.value = ''
  title.value = ''
  amount.value = null
  day.value = 1
  adding.value = true
  try {
    customers.value = (await listCustomers(props.companyId)).contacts
  } catch (e) {
    error.value = e.message
  }
}

async function save() {
  if (sending.value) return
  if (!contactId.value || !title.value.trim() || !amount.value) {
    error.value = 'Choose the client, say what the bill is for, and the amount.'
    return
  }
  if (!Number.isInteger(day.value) || day.value < 1 || day.value > 28) {
    error.value = 'The day of the month is from 1 to 28, so that every month has it.'
    return
  }
  sending.value = true
  error.value = ''
  try {
    await addRepeatingBill(props.companyId, {
      contact_id: contactId.value,
      title: title.value.trim(),
      amount_minor: Math.round(amount.value * 100),
      day_of_month: day.value,
    })
    adding.value = false
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

async function change(bill, what) {
  error.value = ''
  try {
    await changeRepeatingBill(props.companyId, bill.id, what)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <section
    class="repeating"
    aria-label="Bills that repeat each month"
  >
    <header class="head">
      <h3>Bills each month</h3>
      <Button
        v-if="!adding"
        label="Add a monthly bill"
        size="small"
        severity="secondary"
        outlined
        @click="start"
      />
    </header>
    <p
      v-if="!bills.length && !adding"
      class="muted"
    >
      For a client who pays the same every month, for example a care plan. The bill is
      prepared on its day, and you say yes to each one.
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <form
      v-if="adding"
      class="add"
      @submit.prevent="save"
    >
      <div class="field">
        <label :for="clientId">Client</label>
        <select
          :id="clientId"
          v-model="contactId"
        >
          <option value="">
            Choose…
          </option>
          <option
            v-for="customer in customers"
            :key="customer.id"
            :value="customer.id"
          >
            {{ customer.name }}
          </option>
        </select>
      </div>
      <div class="field">
        <label :for="titleId">What is it for?</label>
        <InputText
          :id="titleId"
          v-model="title"
          size="small"
          placeholder="Monthly care"
        />
      </div>
      <div class="field">
        <label :for="amountId">Amount each month</label>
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
        <label :for="dayId">On which day of the month? (1 to 28)</label>
        <InputNumber
          v-model="day"
          :input-id="dayId"
          :min="1"
          :max="28"
          :use-grouping="false"
          size="small"
        />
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
          @click="adding = false"
        />
      </div>
    </form>

    <ul v-if="bills.length">
      <li
        v-for="bill in bills"
        :key="bill.id"
      >
        <span>
          {{ bill.client }}: {{ bill.title }},
          {{ formatMoney(bill.amount_minor, currency) }} on day {{ bill.day_of_month }}
          <em v-if="bill.ends_on">(ended)</em>
          <em v-else-if="bill.paused">(paused)</em>
        </span>
        <span v-if="!bill.ends_on">
          <Button
            v-if="bill.paused"
            label="Resume"
            size="small"
            text
            @click="change(bill, 'resume')"
          />
          <Button
            v-else
            label="Pause"
            size="small"
            text
            @click="change(bill, 'pause')"
          />
          <Button
            label="End"
            size="small"
            severity="secondary"
            text
            @click="change(bill, 'end')"
          />
        </span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.repeating {
  margin-top: 2rem;
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}
.muted {
  color: var(--p-text-muted-color, #64748b);
}
.add {
  display: grid;
  gap: 0.75rem;
  max-width: 24rem;
  margin: 0.75rem 0;
}
.field {
  display: grid;
  gap: 0.25rem;
}
.buttons {
  display: flex;
  gap: 0.5rem;
}
ul {
  list-style: none;
  padding: 0;
}
li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  padding: 0.4rem 0;
}
</style>
