<script setup>
import CopyText from '@/components/common/CopyText.vue'
import { formatDay, formatMoney } from '@/lib/format.js'

/** One invoice, before or after the owner approved it. */

defineProps({
  /** The "invoice" of a "cw.invoice" task */
  invoice: { type: Object, required: true },
  currency: { type: String, default: 'INR' },
  /** The text with its number, once the invoice is approved */
  finalText: { type: String, default: null },
})
</script>

<template>
  <div class="invoice">
    <dl>
      <div>
        <dt>For</dt>
        <dd>{{ invoice.client }}</dd>
      </div>
      <div>
        <dt>Part of quote {{ invoice.quote_number }}</dt>
        <dd>
          {{ formatMoney(invoice.amount_minor, currency) }} of
          {{ formatMoney(invoice.total_minor, currency) }}, {{ invoice.what }}
        </dd>
      </div>
      <div>
        <dt>To pay by</dt>
        <dd>{{ formatDay(invoice.pay_by) }}</dd>
      </div>
    </dl>
    <CopyText
      :text="finalText ?? invoice.text"
      :what="`the invoice for ${invoice.client}`"
      :then="`Now send it to ${invoice.client}.`"
      :can-copy="finalText !== null"
    />
    <small
      v-if="finalText === null"
      class="muted"
    >It gets its number when you approve it.</small>
  </div>
</template>

<style scoped>
.invoice {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

dl {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
}

dl div {
  display: flex;
  flex-wrap: wrap;
  gap: 0 1rem;
}

dt {
  min-width: 9rem;
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
}
</style>
