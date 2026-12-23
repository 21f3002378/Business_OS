<script setup>
import Message from 'primevue/message'
import { computed } from 'vue'

import AnalysisChart from '@/components/numbers/AnalysisChart.vue'
import { formatDay, formatMoney } from '@/lib/format.js'

const props = defineProps({
  /** The result of a "fin.money_report" or "an.weekly_numbers" task. The amounts are calculated by the software. */
  result: { type: Object, required: true },
})

/** @param {number} amount */
const money = (amount) => formatMoney(amount, props.result.currency)

const isEmpty = computed(
  () =>
    !props.result.came_in.length &&
    !props.result.went_out.length &&
    !props.result.owing.length &&
    !props.result.cash_minor,
)

const flows = computed(() => [
  { title: 'Came in', rows: props.result.came_in, total: props.result.in_minor, none: 'Nothing came in.' },
  { title: 'Went out', rows: props.result.went_out, total: props.result.out_minor, none: 'Nothing went out.' },
])

const now = computed(() =>
  [
    ['Cash on hand', props.result.cash_minor],
    ['Held for customers', -props.result.held_minor],
    ['Promised to suppliers', -props.result.promised_minor],
  ].filter(([, amount], index) => index === 0 || amount !== 0),
)
</script>

<template>
  <div class="report">
    <div>
      <p class="headline">
        {{ result.headline }}
      </p>
      <p v-if="result.advice">
        {{ result.advice }}
      </p>
    </div>
    <Message
      v-if="result.words_by === 'code' && !isEmpty"
      severity="info"
    >
      The AI's explanation did not match your records, so you see a plain summary instead.
    </Message>

    <template v-if="!isEmpty">
      <section
        v-for="flow in flows"
        :key="flow.title"
      >
        <h3>{{ flow.title }}</h3>
        <p
          v-if="!flow.rows.length"
          class="muted"
        >
          {{ flow.none }}
        </p>
        <dl v-else>
          <div
            v-for="row in flow.rows"
            :key="row.key"
          >
            <dt>{{ row.label }}</dt>
            <dd class="amount">
              {{ money(row.amount_minor) }}
            </dd>
          </div>
          <div class="total">
            <dt>Together</dt>
            <dd class="amount">
              {{ money(flow.total) }}
            </dd>
          </div>
        </dl>
      </section>

      <section>
        <h3>What you have now</h3>
        <dl>
          <div
            v-for="[label, amount] in now"
            :key="label"
          >
            <dt>{{ label }}</dt>
            <dd class="amount">
              {{ money(amount) }}
            </dd>
          </div>
          <div class="total">
            <dt>{{ result.free_minor < 0 ? 'Missing' : 'Free to spend' }}</dt>
            <dd class="amount">
              {{ money(Math.abs(result.free_minor)) }}
            </dd>
          </div>
        </dl>
      </section>

      <section v-if="result.owing.length">
        <h3>Who owes you</h3>
        <dl>
          <div
            v-for="who in result.owing"
            :key="who.contact_id"
          >
            <dt>{{ who.name }}</dt>
            <dd class="amount">
              {{ money(who.owed_minor) }}
            </dd>
          </div>
          <div class="total">
            <dt>Everybody together</dt>
            <dd class="amount">
              {{ money(result.owed_to_you_minor) }}
            </dd>
          </div>
        </dl>
      </section>
    </template>

    <section
      v-for="each in result.charts || []"
      :key="each.result_id"
      class="chart"
    >
      <h3>{{ each.title }}</h3>
      <p
        v-for="(line, at) in each.sentences"
        :key="at"
      >
        {{ line }}
      </p>
      <AnalysisChart
        :spec="each.chart"
        :columns="each.columns"
        :rows="each.rows"
        :currency="result.currency"
      />
    </section>

    <section v-if="result.key_numbers?.length">
      <h3>Key numbers</h3>
      <dl>
        <div
          v-for="number in result.key_numbers"
          :key="number.label"
        >
          <dt>{{ number.label }}</dt>
          <dd class="amount">
            {{ number.value }}
          </dd>
        </div>
      </dl>
    </section>

    <small class="muted">
      Calculated from your records, {{ formatDay(result.since) }} to {{ formatDay(result.day) }}.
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

dl {
  margin: 0.25rem 0 0;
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

.total {
  border-top: 1px solid var(--p-content-border-color);
  font-weight: 600;
}

.total dt {
  color: inherit;
}
</style>
