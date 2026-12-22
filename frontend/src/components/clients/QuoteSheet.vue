<script setup>
import { computed } from 'vue'

import CopyText from '@/components/common/CopyText.vue'
import { countOf, PART_LABELS } from '@/lib/clientWork.js'
import { formatDay, formatMoney } from '@/lib/format.js'

/** A quote: each line with its price, how it is paid, and the letter. Code worked it all out. */

const props = defineProps({
  quote: { type: Object, required: true },
  currency: { type: String, default: 'INR' },
  client: { type: String, required: true },
  /** The letter may go out: the owner approved the quote. */
  canCopy: { type: Boolean, default: false },
})

const money = (amount) => formatMoney(amount, props.currency)
const discount = computed(() => {
  const all = props.quote.lines.reduce((sum, line) => sum + line.total_minor, 0)
  return all - props.quote.total_minor
})
</script>

<template>
  <div class="quote">
    <table>
      <caption class="hidden">
        Quote for {{ client }}
      </caption>
      <thead>
        <tr>
          <th scope="col">
            Work
          </th>
          <th
            scope="col"
            class="right"
          >
            Price
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="line in quote.lines"
          :key="line.name"
        >
          <td>
            {{ line.name }}
            <small class="muted">
              {{ countOf(line.quantity, line.unit) }} at {{ money(line.price_minor) }}
            </small>
          </td>
          <td class="right amount">
            {{ money(line.total_minor) }}
          </td>
        </tr>
        <tr v-if="quote.discount_percent">
          <td>Discount of {{ quote.discount_percent }}%</td>
          <td class="right amount">
            {{ money(-discount) }}
          </td>
        </tr>
      </tbody>
      <tfoot>
        <tr>
          <th scope="row">
            Total
          </th>
          <td class="right amount">
            {{ money(quote.total_minor) }}
          </td>
        </tr>
      </tfoot>
    </table>

    <dl class="parts">
      <div
        v-for="part in quote.parts"
        :key="part.key"
      >
        <dt>{{ PART_LABELS[part.key] }}</dt>
        <dd class="amount">
          {{ money(part.amount_minor) }}
        </dd>
      </div>
    </dl>
    <small class="muted">Valid until {{ formatDay(quote.valid_until) }}. No GST is calculated.</small>

    <section>
      <h3>The letter to {{ client }}</h3>
      <CopyText
        :text="quote.letter"
        :what="`the quote for ${client}`"
        :then="`Now send it to ${client}.`"
        :can-copy="canCopy"
      />
    </section>
  </div>
</template>

<style scoped>
.quote {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

h3 {
  margin-bottom: 0.375rem;
}

.hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

table {
  position: relative;
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  vertical-align: top;
}

.right {
  padding-left: 1rem;
  text-align: right;
}

td small {
  display: block;
}

tfoot th,
tfoot td {
  border-bottom: 0;
  font-size: 1.125rem;
  font-weight: 600;
}

.parts {
  margin: 0;
}

.parts div {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.25rem 0;
}

.parts dd {
  margin: 0;
}
</style>
