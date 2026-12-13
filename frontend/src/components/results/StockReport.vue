<script setup>
import Message from 'primevue/message'
import { computed } from 'vue'

import { formatDay, formatDays, formatQuantity } from '@/lib/format.js'

/**
 * @typedef {object} Row
 * @property {string} item_id
 * @property {string} name
 * @property {string} unit
 * @property {string} on_hand
 * @property {number | null} days_left
 * @property {number} reorder_days
 * @property {string | null} on_order
 * @property {string | null} expected_on
 * @property {string} [why]
 */

const props = defineProps({
  /** The result of an "inv.stock_report" task. The numbers are calculated by the software. */
  result: { type: Object, required: true },
})

const isEmpty = computed(
  () => !props.result.to_reorder.length && !props.result.enough.length && !props.result.can_make.length,
)

/** @param {Row} row */
const lasts = (row) => (row.days_left === null ? 'Not used lately' : formatDays(row.days_left))

/** @param {Row} row */
function coming(row) {
  if (!row.on_order) return ''
  const when = row.expected_on ? `, expected ${formatDay(row.expected_on)}` : ''
  return `${formatQuantity(row.on_order, row.unit)} on order${when}.`
}
</script>

<template>
  <div class="report">
    <p class="headline">
      {{ result.headline }}
    </p>
    <Message
      v-if="result.words_by === 'code' && !isEmpty"
      severity="info"
    >
      The AI's explanation did not match your records, so you see a plain summary instead.
    </Message>

    <section
      v-if="result.to_reorder.length"
      class="section"
    >
      <h3>To reorder</h3>
      <ol>
        <li
          v-for="row in result.to_reorder"
          :key="row.item_id"
        >
          <p class="row-title">
            <strong>{{ row.name }}</strong>
            <span class="nowrap">{{ lasts(row) }}</span>
          </p>
          <p>{{ row.why }}</p>
          <small class="muted">
            {{ formatQuantity(row.on_hand, row.unit) }} left. Reorder at
            {{ formatDays(row.reorder_days) }}. {{ coming(row) }}
          </small>
        </li>
      </ol>
    </section>

    <section
      v-if="result.can_make.length"
      class="section"
    >
      <h3>What you can still make</h3>
      <p v-if="result.production">
        {{ result.production }}
      </p>
      <div class="table">
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th class="right">
                Still possible
              </th>
              <th>Stopped by</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="product in result.can_make"
              :key="product.item_id"
            >
              <td>{{ product.name }}</td>
              <td class="right amount">
                {{ formatQuantity(String(product.quantity), product.unit) }}
              </td>
              <td>{{ product.limited_by.join(' and ') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <small class="muted">
        Each number is for that product alone. Products share materials, so do not add them up.
      </small>
    </section>

    <section
      v-if="result.enough.length"
      class="section"
    >
      <h3>Enough for now</h3>
      <p>
        <span
          v-for="(row, index) in result.enough"
          :key="row.item_id"
        >{{ index ? ', ' : '' }}{{ row.name }} ({{ lasts(row).toLowerCase() }})</span>
      </p>
    </section>

    <small class="muted">
      Calculated from your records on {{ formatDay(result.day) }}.
    </small>
  </div>
</template>

<style scoped>
.report {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}

ol {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  padding: 0.75rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.row-title {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
}

.table {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  padding: 0.5rem 0.75rem 0.5rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
  text-align: left;
  vertical-align: top;
}

th {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
  font-weight: 500;
}

.right {
  text-align: right;
}
</style>
