<script setup>
import { formatDay, formatMoney, formatQuantity } from '@/lib/format.js'

/**
 * @typedef {object} Line
 * @property {string} item_id
 * @property {string} name
 * @property {string} unit
 * @property {string} quantity
 * @property {number} price_minor
 * @property {number} total_minor
 */

defineProps({
  /** One per supplier, as the Procurement Manager's plan has them. */
  orders: { type: Array, required: true },
  currency: { type: String, default: 'INR' },
  /** Also show why each supplier was chosen. */
  withReasons: { type: Boolean, default: false },
})
</script>

<template>
  <div class="orders">
    <section
      v-for="order in orders"
      :key="order.supplier_id"
    >
      <h4>
        <span>{{ order.supplier_name }}</span>
        <span class="nowrap amount">{{ formatMoney(order.total_minor, currency) }}</span>
      </h4>
      <small class="muted">Arrives by {{ formatDay(order.arrives_on) }}</small>
      <p v-if="withReasons && order.why">
        {{ order.why }}
      </p>
      <ul>
        <li
          v-for="line in order.lines"
          :key="line.item_id"
        >
          <span>
            {{ line.name }}
            <small class="muted">
              {{ formatQuantity(line.quantity, line.unit) }} at
              {{ formatMoney(line.price_minor, currency) }}
            </small>
          </span>
          <span class="nowrap amount">{{ formatMoney(line.total_minor, currency) }}</span>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.orders {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

h4,
li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  margin: 0;
}

h4 {
  font-weight: 600;
}

ul {
  margin: 0.25rem 0 0;
  padding: 0;
  list-style: none;
}

li {
  padding: 0.375rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

li small {
  display: block;
}
</style>
