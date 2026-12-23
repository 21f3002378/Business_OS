<script setup>
import Chart from 'primevue/chart'
import { computed } from 'vue'

import AnalysisTable from '@/components/numbers/AnalysisTable.vue'
import { formatMoney } from '@/lib/format.js'

/**
 * One chart of an answer. Calm: one colour for one series, a second one only to compare, a guess
 * dashed (line) or light (bar) and named "a rough guess" in its label. Colours are the validated
 * slots of the dataviz palette, in their fixed order.
 */
const props = defineProps({
  /** A ChartSpec from the server. */
  spec: { type: Object, required: true },
  /** The table of the result, shown when the spec is a table (or draws no chart). */
  columns: { type: Array, default: () => [] },
  rows: { type: Array, default: () => [] },
  currency: { type: String, default: 'INR' },
})

// Categorical slots 1 to 8, light surface (references/palette.md)
const COLOURS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
const INK = '#666666'
const LONG_LABEL = 14

const isTable = computed(() => props.spec.type === 'table' || !props.spec.series?.length)

/** @param {number} value */
const say = (value) => {
  if (props.spec.unit === 'money') return formatMoney(value, props.currency)
  if (props.spec.unit === 'percent') return `${value}%`
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 }).format(value)
}

const horizontal = computed(
  () =>
    props.spec.type === 'bar' &&
    (props.spec.labels || []).some((label) => String(label).length > LONG_LABEL),
)

/** Light version of a colour, for a guessed bar. */
const light = (colour) => `${colour}55`

const data = computed(() => {
  const { type, labels, series } = props.spec
  if (type === 'donut') {
    const only = series[0]
    return {
      labels,
      datasets: [
        {
          label: only.label,
          data: only.values,
          backgroundColor: labels.map((_, at) => COLOURS[at % COLOURS.length]),
          borderColor: '#ffffff',
          borderWidth: 2,
        },
      ],
    }
  }
  return {
    labels,
    datasets: series.map((each, at) => {
      const colour = COLOURS[at % COLOURS.length]
      const guess = each.kind === 'guess'
      if (type === 'line') {
        return {
          label: each.label,
          data: each.values,
          borderColor: colour,
          backgroundColor: colour,
          borderWidth: 2,
          borderDash: guess ? [6, 4] : [],
          pointRadius: 3,
          pointHoverRadius: 6,
          tension: 0.25,
        }
      }
      return {
        label: each.label,
        data: each.values,
        backgroundColor: guess ? light(colour) : colour,
        borderColor: colour,
        borderWidth: guess ? 1 : 0,
        borderRadius: 4,
        maxBarThickness: 36,
      }
    }),
  }
})

const options = computed(() => {
  const many = (props.spec.series || []).length > 1
  const donut = props.spec.type === 'donut'
  const value = horizontal.value ? 'x' : 'y'
  const scales = donut
    ? {}
    : {
        [value]: {
          beginAtZero: true,
          border: { display: false },
          grid: { color: '#f0f0f0' },
          ticks: { color: INK, callback: (tick) => say(tick) },
        },
        [value === 'y' ? 'x' : 'y']: {
          border: { color: '#d4d4d4' },
          grid: { display: false },
          ticks: { color: INK },
        },
      }
  return {
    maintainAspectRatio: false,
    indexAxis: horizontal.value ? 'y' : 'x',
    interaction: { mode: donut ? 'nearest' : 'index', intersect: donut },
    plugins: {
      legend: {
        display: many || donut,
        position: 'bottom',
        labels: { color: INK, usePointStyle: true, boxWidth: 8 },
      },
      tooltip: {
        titleFont: { size: 14 },
        bodyFont: { size: 16, weight: '600' },
        padding: 10,
        callbacks: {
          label: (item) => {
            const raw = donut ? item.raw : item.parsed[horizontal.value ? 'x' : 'y']
            return `${item.dataset.label}: ${say(raw)}`
          },
        },
      },
    },
    scales,
  }
})

const height = computed(() => {
  if (!horizontal.value) return '18rem'
  return `${Math.max(12, (props.spec.labels?.length || 1) * 2.6 + 4)}rem`
})
</script>

<template>
  <div class="analysis-chart">
    <AnalysisTable
      v-if="isTable"
      :columns="columns"
      :rows="rows"
      :currency="currency"
    />
    <div
      v-else
      class="canvas"
      :style="{ height }"
      role="img"
      :aria-label="spec.title"
    >
      <Chart
        :type="spec.type === 'donut' ? 'doughnut' : spec.type"
        :data="data"
        :options="options"
      />
    </div>
  </div>
</template>

<style scoped>
.canvas {
  position: relative;
  width: 100%;
}
.canvas :deep(canvas) {
  max-width: 100%;
}
</style>
