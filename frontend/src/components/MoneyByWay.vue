<script setup>
import { ref, watch } from 'vue'

import { getMoneyInWays } from '@/api/ledger.js'
import { formatMoney } from '@/lib/format.js'

/** The money that came in this month, for each way it came. Calculated by the server. */

const props = defineProps({
  companyId: { type: String, required: true },
  // Changes when money was written down, so the part loads again
  stamp: { type: [Object, Number, String], default: null },
})

const WORDS = {
  cash: 'Cash',
  bank: 'Bank',
  upi: 'UPI',
  card: 'Card',
  cheque: 'Cheque',
  other: 'Other',
}
const found = ref(null)

watch(
  [() => props.companyId, () => props.stamp],
  async ([companyId]) => {
    try {
      const answer = await getMoneyInWays(companyId)
      if (companyId === props.companyId) found.value = answer
    } catch {
      found.value = null
    }
  },
  { immediate: true },
)
</script>

<template>
  <section
    v-if="found?.ways.length"
    class="section"
  >
    <h2>How money came in this month</h2>
    <ul class="panel ways">
      <li
        v-for="way in found.ways"
        :key="way.paid_by ?? 'not-said'"
      >
        <span>{{ way.paid_by ? (WORDS[way.paid_by] ?? way.paid_by) : 'Way not written down' }}</span>
        <span class="amount">{{ formatMoney(way.amount_minor, found.currency) }}</span>
      </li>
      <li class="total">
        <span>Total</span>
        <span class="amount">{{ formatMoney(found.total_minor, found.currency) }}</span>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.ways {
  margin: 0;
  padding: 0 1rem;
  list-style: none;
}
.ways li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.625rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}
.ways li:last-child {
  border-bottom: 0;
}
.amount {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.total {
  font-weight: 600;
}
</style>
