<script setup>
import Button from 'primevue/button'
import { computed, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import LoadError from '@/components/common/LoadError.vue'
import StatTile from '@/components/common/StatTile.vue'
import { formatDay, formatMoney } from '@/lib/format.js'
import { useReportStore } from '@/stores/overview.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/** Money that came in and went out in a month or a quarter. Not a balance sheet. */

const PERIODS = [
  { value: 'month:0', label: 'This month' },
  { value: 'month:1', label: 'Last month' },
  { value: 'quarter:0', label: 'This quarter' },
  { value: 'quarter:1', label: 'Last quarter' },
]

const session = useSessionStore()
const report = useReportStore()
const talk = useTalkStore()
const route = useRoute()
const router = useRouter()

const period = computed(() => {
  const wanted = `${route.query.kind}:${route.query.back}`
  return PERIODS.some(({ value }) => value === wanted) ? wanted : 'month:0'
})
const chosen = computed(() => PERIODS.find(({ value }) => value === period.value))

function choose(value) {
  const [kind, back] = value.split(':')
  router.replace({ query: { ...route.query, kind, back } })
}

const load = () => report.load(session.currentCompanyId, period.value)
watch(
  [() => session.currentCompanyId, period],
  ([companyId]) => {
    if (companyId) load()
  },
  { immediate: true },
)

/** @param {number} amount */
const money = (amount) => formatMoney(amount, report.data?.currency)
const nothing = computed(
  () => report.data && (!report.data.records_since || report.data.records_since > report.data.end),
)

const tiles = computed(() => {
  const data = report.data
  if (!data) return []
  return [
    {
      label: 'Earned',
      value: money(data.earned_minor),
      note: data.from_held_minor
        ? `${money(data.from_held_minor)} of it was paid ahead before`
        : null,
    },
    { label: 'Costs', value: money(data.spent_minor), note: null },
    { label: 'Left over', value: money(data.left_over_minor), note: null },
    {
      label: 'Cash at the end',
      value: money(data.cash_end_minor),
      note: `At the start: ${money(data.cash_start_minor)}`,
    },
  ]
})

/** What moved the cash and is not earned or spent. */
const apart = computed(() => {
  const data = report.data
  if (!data) return []
  return [
    ['Paid ahead by customers, not earned yet', data.paid_ahead_minor],
    ['Given back to customers', data.given_back_minor],
    ['Put in by the owner', data.from_owner_minor],
  ].filter(([, amount]) => amount)
})

function talkAboutIt() {
  talk.draft = `How did ${chosen.value.label.toLowerCase()} go?`
  talk.open = true
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Report</h1>
        <p class="muted">
          Money that came in and went out. This is not a balance sheet.
        </p>
      </div>
      <RouterLink
        :to="{ name: 'money' }"
        class="link-button"
      >
        Back to Money
      </RouterLink>
    </header>

    <div
      class="buttons"
      role="group"
      aria-label="Which time"
    >
      <Button
        v-for="each in PERIODS"
        :key="each.value"
        type="button"
        :label="each.label"
        size="small"
        :severity="each.value === period ? undefined : 'secondary'"
        :outlined="each.value !== period"
        :aria-pressed="each.value === period"
        @click="choose(each.value)"
      />
    </div>

    <LoadError
      v-if="report.error"
      :message="report.error.message"
      @retry="load"
    />
    <p
      v-else-if="!report.data"
      class="muted"
    >
      Adding up...
    </p>
    <template v-else>
      <p class="muted">
        {{ formatDay(report.data.start) }} to {{ formatDay(report.data.end) }}
        <template v-if="report.data.records_since > report.data.start && !nothing">
          · records only since {{ formatDay(report.data.records_since) }}
        </template>
      </p>
      <p v-if="nothing">
        Nobody has written down any money for this time.
      </p>
      <template v-else>
        <dl class="tiles">
          <StatTile
            v-for="tile in tiles"
            :key="tile.label"
            :label="tile.label"
            :value="tile.value"
            :note="tile.note"
          />
        </dl>

        <div class="pair">
          <section
            v-for="[heading, rows] in [
              ['What was earned', report.data.earned],
              ['What it cost', report.data.spent],
            ]"
            :key="heading"
          >
            <h2>{{ heading }}</h2>
            <p
              v-if="!rows.length"
              class="muted"
            >
              Nothing.
            </p>
            <ul v-else>
              <li
                v-for="row in rows"
                :key="row.key"
              >
                <span>{{ row.label }}</span>
                <span class="value">{{ money(row.amount_minor) }}</span>
              </li>
            </ul>
          </section>
        </div>

        <section v-if="apart.length">
          <h2>Not earned and not a cost</h2>
          <ul>
            <li
              v-for="[label, amount] in apart"
              :key="label"
            >
              <span>{{ label }}</span>
              <span class="value">{{ money(amount) }}</span>
            </li>
          </ul>
        </section>
      </template>

      <section>
        <h2>Open today</h2>
        <ul>
          <li>
            <span>Customers owe you</span>
            <span class="value">{{ money(report.data.owed_to_you_minor) }}</span>
          </li>
          <li>
            <span>You still have to pay suppliers</span>
            <span class="value">{{ money(report.data.you_owe_minor) }}</span>
          </li>
          <li>
            <span>Held for customers</span>
            <span class="value">{{ money(report.data.held_minor) }}</span>
          </li>
        </ul>
      </section>

      <div class="buttons">
        <Button
          type="button"
          label="Talk about it"
          @click="talkAboutIt"
        />
      </div>
    </template>
  </section>
</template>

<style scoped>
.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 13rem), 1fr));
  gap: 1rem 1.5rem;
  margin: 0;
}

.pair {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr));
  gap: 1.5rem 2rem;
}

h2 {
  margin-bottom: 0.375rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.5rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.value {
  font-variant-numeric: tabular-nums;
  font-weight: 650;
}
</style>
