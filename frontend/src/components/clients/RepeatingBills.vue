<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'

import { changeRepeatingBill, listRepeatingBills } from '@/api/clientWork.js'
import { formatMoney } from '@/lib/format.js'

/** Bills that repeat each month. The owner can pause, resume or end them. */

const props = defineProps({
  companyId: { type: String, required: true },
  currency: { type: String, default: 'INR' },
})

const bills = ref(/** @type {import('@/api/clientWork.js').RepeatingBill[]} */ ([]))
const error = ref('')

async function load() {
  try {
    bills.value = (await listRepeatingBills(props.companyId)).bills
  } catch (e) {
    error.value = e.message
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
    v-if="bills.length || error"
    class="repeating"
    aria-label="Bills that repeat each month"
  >
    <h3>Bills each month</h3>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <ul>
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
ul {
  list-style: none;
  padding: 0;
}
li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}
</style>
