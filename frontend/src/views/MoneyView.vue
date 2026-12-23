<script setup>
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Select from 'primevue/select'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import LoadError from '@/components/common/LoadError.vue'
import MoneyByWay from '@/components/money/MoneyByWay.vue'
import OpenBills from '@/components/money/OpenBills.vue'
import StatTile from '@/components/common/StatTile.vue'
import { formatDay, formatMoney } from '@/lib/format.js'
import { ledgerKindLabel, ledgerKindOptions } from '@/lib/labels.js'
import { useLedgerEntriesStore, useLedgerSummaryStore } from '@/stores/ledger.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const summary = useLedgerSummaryStore()
const entries = useLedgerEntriesStore()

const ALL = 'all'
const kind = ref(ALL)
const kindOptions = [{ value: ALL, label: 'All entries' }, ...ledgerKindOptions]

function loadSummary() {
  return summary.load(session.currentCompanyId)
}

function loadEntries() {
  return entries.load(session.currentCompanyId, { kind: kind.value === ALL ? null : kind.value })
}

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (companyId) loadSummary()
  },
  { immediate: true },
)
watch(
  [() => session.currentCompanyId, kind],
  ([companyId]) => {
    if (companyId) loadEntries()
  },
  { immediate: true },
)

function paid() {
  loadSummary()
  loadEntries()
}

/** @param {number} amount */
const money = (amount) => formatMoney(amount, summary.data?.currency)

const tiles = computed(() => {
  if (!summary.data) return []
  const totals = summary.data
  return [
    {
      label: 'Cash on hand',
      value: money(totals.cash_minor),
      note: totals.held_minor ? `${money(totals.yours_minor)} of it is yours` : null,
    },
    {
      label: 'Held for customers',
      value: money(totals.held_minor),
      note: 'Paid in advance, not delivered yet',
    },
    { label: 'Customers owe you', value: money(totals.owed_to_you_minor), note: null },
    {
      label: 'Promised to suppliers',
      value: money(totals.promised_minor),
      note: 'Ordered, not paid yet',
    },
  ]
})

/** Only money in and money out change the cash, so only they get a sign. */
function signedAmount({ kind: entryKind, amount_minor: amount }) {
  if (entryKind === 'income') return `+${money(amount)}`
  return money(entryKind === 'expense' ? -amount : amount)
}

/** Nothing loaded yet, so "try again" starts over; otherwise it continues the list. */
function retryEntries() {
  if (entries.items) entries.loadMore()
  else loadEntries()
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Money</h1>
        <p class="muted">
          What you have, what customers owe you, and every entry behind it.
        </p>
      </div>
      <RouterLink
        :to="{ name: 'report' }"
        class="link-button"
      >
        Report of a month or a quarter
      </RouterLink>
      <RouterLink
        :to="{ name: 'numbers' }"
        class="link-button"
      >
        Numbers and questions
      </RouterLink>
      <RouterLink
        v-if="!session.currentMembership.is_sample"
        :to="{ name: 'import' }"
        class="link-button"
      >
        Bring in customers and bills
      </RouterLink>
    </header>

    <LoadError
      v-if="summary.error"
      :message="summary.error.message"
      @retry="loadSummary"
    />
    <p
      v-else-if="!summary.data"
      class="muted"
    >
      Loading the totals...
    </p>
    <template v-else>
      <dl class="panel tiles">
        <StatTile
          v-for="tile in tiles"
          :key="tile.label"
          v-bind="tile"
        />
      </dl>

      <MoneyByWay
        :company-id="session.currentCompanyId"
        :stamp="summary.data"
      />

      <section class="section">
        <h2>Who owes you</h2>
        <ul
          v-if="summary.data.customers.length"
          class="panel owed"
        >
          <li
            v-for="customer in summary.data.customers"
            :key="customer.contact_id"
          >
            <span>{{ customer.name }}</span>
            <span class="amount">{{ money(customer.owed_to_you_minor) }}</span>
          </li>
        </ul>
        <p
          v-else
          class="muted"
        >
          Nobody owes you money right now.
        </p>
      </section>
    </template>

    <OpenBills
      :company-id="session.currentCompanyId"
      @paid="paid"
    />

    <section class="section">
      <div class="page-header">
        <h2 id="entries-title">
          Entries
        </h2>
        <Select
          v-model="kind"
          :options="kindOptions"
          option-label="label"
          option-value="value"
          aria-label="Show"
          size="small"
        />
      </div>

      <p
        v-if="!entries.items && !entries.error"
        class="muted"
      >
        Loading the entries...
      </p>
      <DataTable
        v-else-if="entries.items"
        :value="entries.items"
        data-key="id"
        size="small"
        class="panel"
        aria-labelledby="entries-title"
      >
        <template #empty>
          There are no entries here yet.
        </template>
        <Column header="Date">
          <template #body="{ data }">
            <span class="nowrap">{{ formatDay(data.entry_date) }}</span>
          </template>
        </Column>
        <Column header="What">
          <template #body="{ data }">
            {{ data.description }}
            <small class="muted entry-kind">
              {{ ledgerKindLabel(data.kind) }}{{ data.contact_name ? ` · ${data.contact_name}` : '' }}{{ data.status === 'cancelled' ? ' · Cancelled' : '' }}
            </small>
          </template>
        </Column>
        <Column
          header="Amount"
          header-class="right"
          body-class="right"
        >
          <template #body="{ data }">
            <span
              class="amount"
              :class="{ cancelled: data.status === 'cancelled' }"
            >{{ signedAmount(data) }}</span>
          </template>
        </Column>
      </DataTable>

      <LoadError
        v-if="entries.error"
        :message="entries.error.message"
        @retry="retryEntries"
      />
      <div v-else-if="entries.nextCursor">
        <Button
          label="Show more"
          severity="secondary"
          outlined
          size="small"
          :loading="entries.loading"
          @click="entries.loadMore"
        />
      </div>
    </section>
  </section>
</template>

<style scoped>
.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr));
  gap: 1.25rem 1.5rem;
  margin: 0;
  padding: 1.25rem;
}

.owed {
  margin: 0;
  padding: 0.25rem 1.25rem;
  list-style: none;
}

.owed li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.5rem 0;
}

.owed li + li {
  border-top: 1px solid var(--p-content-border-color);
}

.entry-kind {
  display: block;
}

.cancelled {
  text-decoration: line-through;
}
</style>
