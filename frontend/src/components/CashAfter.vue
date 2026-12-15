<script setup>
import { computed } from 'vue'

import { formatMoney } from '@/lib/format.js'

const props = defineProps({
  /** Calculated by the software: what is left after a purchase. */
  money: { type: Object, required: true },
  currency: { type: String, default: 'INR' },
})

const rows = computed(() =>
  [
    ['Cash on hand', props.money.cash_minor],
    ['Held for customers', -props.money.held_minor],
    ['Already promised to suppliers', -props.money.promised_minor],
    ['This purchase', -props.money.purchase_minor],
  ].filter(([, amount], index) => index === 0 || amount !== 0),
)
</script>

<template>
  <dl>
    <div
      v-for="[label, amount] in rows"
      :key="label"
    >
      <dt>{{ label }}</dt>
      <dd class="nowrap">
        {{ formatMoney(amount, currency) }}
      </dd>
    </div>
    <div
      v-if="money.keep_minor"
      class="kept"
    >
      <dt>You keep in hand</dt>
      <dd class="nowrap">
        {{ formatMoney(money.keep_minor, currency) }}
      </dd>
    </div>
    <div class="left">
      <dt>{{ money.left_minor < 0 ? 'Missing' : 'Left for the business' }}</dt>
      <dd class="nowrap">
        {{ formatMoney(Math.abs(money.left_minor), currency) }}
      </dd>
    </div>
  </dl>
</template>

<style scoped>
dl {
  margin: 0;
}

dl > div {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.25rem 0;
}

dt {
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
}

.left {
  border-top: 1px solid var(--p-content-border-color);
  font-weight: 600;
}

.left dt {
  color: inherit;
}
</style>
