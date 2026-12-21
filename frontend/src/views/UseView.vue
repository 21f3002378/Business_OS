<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { getUse, putBudget } from '@/api/use.js'
import LoadError from '@/components/common/LoadError.vue'
import { formatDay, plural } from '@/lib/format.js'
import { useSessionStore } from '@/stores/session.js'

/** What the AI did for this company: one large number, the last 30 days, and the budget. */

const session = useSessionStore()
const use = ref(null)
const failed = ref('')
const budget = ref('')
const saving = ref(false)
const saved = ref(false)
const problem = ref('')
const pointed = ref(null)

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId) return
  failed.value = ''
  try {
    const found = await getUse(companyId)
    if (companyId !== session.currentCompanyId) return
    use.value = found
    budget.value = found.budget.monthly_credits ?? ''
  } catch (e) {
    if (companyId === session.currentCompanyId) failed.value = e.message
  }
}
watch(
  () => session.currentCompanyId,
  () => {
    use.value = null
    saved.value = false
    problem.value = ''
    load()
  },
  { immediate: true },
)

/** Credits while they are on, otherwise the calls to the AI. */
const measure = computed(() => (use.value?.credits_on ? 'credits' : 'calls'))
const unit = computed(() => (measure.value === 'credits' ? 'credits' : 'AI calls'))
/** "1 AI call", "2 AI calls", "1 credit", "5 credits" */
const named = (count) =>
  measure.value === 'credits' ? plural(count, 'credit') : plural(count, 'AI call')
const amount = (row) => named(row[measure.value])

const bars = computed(() => {
  const days = use.value?.by_day ?? []
  const most = Math.max(1, ...days.map((day) => day[measure.value]))
  return days.map((day) => ({ ...day, height: (day[measure.value] / most) * 100 }))
})

const parts = computed(() => {
  if (!use.value) return []
  const found = [
    {
      title: 'By employee',
      rows: use.value.by_member.map((row) => ({
        ...row,
        note: [row.title, row.department].filter(Boolean).join(' · '),
      })),
    },
    { title: 'By department', rows: use.value.by_department },
    { title: 'By kind of work', rows: use.value.by_kind },
    { title: 'By level of the AI', rows: use.value.by_level },
  ]
  return found.filter((part) => part.rows.length)
})

async function save() {
  problem.value = ''
  saved.value = false
  const text = String(budget.value ?? '').trim()
  const value = text === '' ? null : Number(text)
  if (value !== null && (!Number.isInteger(value) || value < 0)) {
    problem.value = 'Write a whole number of credits, or leave it empty for no budget.'
    return
  }
  saving.value = true
  try {
    const found = await putBudget(session.currentCompanyId, value)
    use.value = { ...use.value, budget: found }
    saved.value = true
  } catch (e) {
    problem.value = e.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="page page-narrow use">
    <header>
      <h1>Use</h1>
      <p class="muted">
        What your AI employees used. All numbers are counted from the work they did.
      </p>
    </header>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="!use"
      class="muted"
    >
      Loading...
    </p>
    <template v-else>
      <section class="panel">
        <p class="label">
          This month
        </p>
        <p class="big">
          {{ amount(use.month) }}
        </p>
        <p class="muted">
          Today {{ amount(use.today) }}. At this pace about
          {{ named(use.forecast) }} by the end of the month.
        </p>
        <p
          v-if="!use.credits_on"
          class="muted"
        >
          Credits are off. Nothing is charged.
        </p>
      </section>

      <section class="panel">
        <h2>The last 30 days</h2>
        <p
          class="muted readout"
          aria-live="polite"
        >
          <template v-if="pointed">
            {{ formatDay(pointed.day) }}: {{ amount(pointed) }}
          </template>
          <template v-else>
            {{ unit === 'credits' ? 'Credits' : 'AI calls' }} a day. Point at a day to read it.
          </template>
        </p>
        <div
          class="bars"
          role="img"
          :aria-label="`${unit} a day for the last 30 days`"
          @pointerleave="pointed = null"
        >
          <span
            v-for="bar in bars"
            :key="bar.day"
            class="slot"
            :title="`${formatDay(bar.day)}: ${amount(bar)}`"
            @pointerenter="pointed = bar"
          >
            <span
              v-if="bar.height"
              class="bar"
              :style="{ height: `max(3px, ${bar.height}%)` }"
            />
          </span>
        </div>
        <div
          v-if="bars.length"
          class="ends muted"
        >
          <span>{{ formatDay(bars[0].day) }}</span>
          <span>{{ formatDay(bars[bars.length - 1].day) }}</span>
        </div>
      </section>

      <section
        v-for="part in parts"
        :key="part.title"
        class="panel"
      >
        <h2>{{ part.title }} <span class="muted small">this month</span></h2>
        <ul class="rows">
          <li
            v-for="row in part.rows"
            :key="row.member_id ?? row.name"
          >
            <span>
              {{ row.name }}
              <span
                v-if="row.note"
                class="muted note"
              >{{ row.note }}</span>
            </span>
            <strong>{{ amount(row) }}</strong>
          </li>
        </ul>
      </section>

      <section class="panel">
        <h2>Budget</h2>
        <p
          v-if="use.budget.monthly_credits !== null"
          class="spent"
        >
          {{ use.budget.spent }} of {{ use.budget.monthly_credits }} credits used this month.
        </p>
        <p class="muted">
          <template v-if="use.credits_on">
            When the budget is used up, paid work waits until you raise it or the next month
            begins. Free work goes on.
          </template>
          <template v-else>
            Budgets count credits. Credits are off, so nothing is stopped.
          </template>
        </p>
        <form
          class="budget"
          @submit.prevent="save"
        >
          <label for="use-budget">Credits a month, for this company (empty: no budget)</label>
          <div>
            <input
              id="use-budget"
              v-model="budget"
              inputmode="numeric"
              autocomplete="off"
            >
            <Button
              type="submit"
              label="Save"
              :loading="saving"
            />
          </div>
        </form>
        <Message
          v-if="problem"
          severity="error"
        >
          {{ problem }}
        </Message>
        <p
          v-else-if="saved"
          role="status"
        >
          Saved.
        </p>
      </section>
    </template>
  </section>
</template>

<style scoped>
.use {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.panel {
  padding: 1rem;
}
.panel h2 {
  margin-top: 0;
}
.panel p {
  margin: 0.25rem 0;
}
.label {
  color: var(--p-text-muted-color);
}
.big {
  font-size: 2.25rem;
  font-weight: 650;
  line-height: 1.2;
}
.small {
  font-size: 0.8125rem;
  font-weight: 400;
}
.readout {
  min-height: 1.5em;
}
.bars {
  display: flex;
  align-items: stretch;
  gap: 2px;
  height: 7rem;
  margin-top: 0.5rem;
  border-bottom: 1px solid var(--p-content-border-color);
}
.slot {
  flex: 1;
  display: flex;
  align-items: flex-end;
  min-width: 0;
}
.slot:hover {
  background: var(--p-content-hover-background);
}
.bar {
  width: 100%;
  border-radius: 4px 4px 0 0;
  background: var(--p-primary-color);
}
.ends {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  margin-top: 0.25rem;
}
.rows {
  margin: 0;
  padding: 0;
  list-style: none;
}
.rows li {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 1rem;
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}
.rows li:last-child {
  border-bottom: 0;
}
.rows strong {
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}
.note {
  display: block;
  font-size: 0.8125rem;
}
.budget {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  margin-top: 0.75rem;
}
.budget div {
  display: flex;
  gap: 0.5rem;
}
.budget input {
  flex: 1;
  min-width: 0;
  max-width: 12rem;
  padding: 0.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
  font: inherit;
}
</style>
