<script setup>
import { formatMoney } from '@/lib/format.js'

defineProps({
  /** The columns of a result: key, label, kind. */
  columns: { type: Array, required: true },
  rows: { type: Array, required: true },
  currency: { type: String, default: 'INR' },
})

/**
 * @param {any} value
 * @param {string} kind
 * @param {string} currency
 */
function show(value, kind, currency) {
  if (value === null || value === undefined || value === '') return ''
  if (kind === 'money' && typeof value === 'number') return formatMoney(value, currency)
  if (kind === 'percent' && typeof value === 'number') return `${value}%`
  if (typeof value === 'number') return new Intl.NumberFormat('en-IN').format(value)
  return String(value)
}
</script>

<template>
  <div
    class="box"
    tabindex="0"
  >
    <table>
      <thead>
        <tr>
          <th
            v-for="column in columns"
            :key="column.key"
            scope="col"
            :class="column.kind"
          >
            {{ column.label }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="(row, at) in rows"
          :key="at"
        >
          <td
            v-for="column in columns"
            :key="column.key"
            :class="column.kind"
          >
            {{ show(row[column.key], column.kind, currency) }}
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.box {
  max-height: 18rem;
  overflow: auto;
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.5rem;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.9rem;
}
th,
td {
  padding: 0.45rem 0.75rem;
  text-align: left;
  white-space: nowrap;
}
th {
  position: sticky;
  top: 0;
  background: var(--p-content-background, #fff);
  font-weight: 600;
  color: #666;
}
tr + tr td {
  border-top: 1px solid #f0f0f0;
}
.money,
.number,
.percent,
.hours,
.minutes {
  text-align: right;
}
</style>
