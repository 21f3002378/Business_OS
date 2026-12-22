<script setup>
import Message from 'primevue/message'

import CashAfter from '@/components/results/CashAfter.vue'
import { formatMoney } from '@/lib/format.js'

defineProps({
  /** The result of a "fin.funds_check" task. The amounts are calculated by the software. */
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="check">
    <div>
      <p class="headline">
        {{ result.headline }}
      </p>
      <p v-if="result.advice">
        {{ result.advice }}
      </p>
    </div>
    <Message
      v-if="result.words_by === 'code' && result.purchase_minor"
      severity="info"
    >
      The AI's explanation did not match your records, so you see a plain summary instead.
    </Message>
    <template v-if="result.purchase_minor">
      <CashAfter
        :money="result"
        :currency="result.currency"
      />
      <small class="muted">
        A usual month costs {{ formatMoney(result.usual_month_minor, result.currency) }}, without
        supplies.
      </small>
    </template>
  </div>
</template>

<style scoped>
.check {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}
</style>
