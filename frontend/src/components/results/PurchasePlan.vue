<script setup>
import Message from 'primevue/message'

import PurchaseLines from '@/components/results/PurchaseLines.vue'
import { formatDay, formatMoney } from '@/lib/format.js'

defineProps({
  /** The result of an "inv.restock_plan" task. The numbers are calculated by the software. */
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="plan">
    <p class="headline">
      {{ result.headline }}
    </p>
    <Message
      v-if="result.words_by === 'code' && result.orders.length"
      severity="info"
    >
      The AI's explanation did not match your records, so you see a plain summary instead.
    </Message>

    <template v-if="result.orders.length">
      <PurchaseLines
        :orders="result.orders"
        :currency="result.currency"
        with-reasons
      />
      <p class="total">
        <span>Together</span>
        <span class="amount">{{ formatMoney(result.total_minor, result.currency) }}</span>
      </p>
    </template>

    <section v-if="result.skipped.length">
      <h3>Not bought now</h3>
      <ul>
        <li
          v-for="item in result.skipped"
          :key="item.name"
        >
          {{ item.name }}. {{ item.reason }}
        </li>
      </ul>
    </section>

    <small class="muted">
      Calculated from your records on {{ formatDay(result.day) }},
      <template v-if="result.cover_days">
        so that the stock lasts {{ result.cover_days }} days.
      </template>
      <template v-else>
        with the quantities you asked for.
      </template>
    </small>
  </div>
</template>

<style scoped>
.plan {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}

.total {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--p-content-border-color);
  font-weight: 600;
}

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}
</style>
