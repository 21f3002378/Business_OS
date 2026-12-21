<script setup>
import Card from 'primevue/card'
import { computed, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import { formatCount, formatDays, formatMoney } from '@/lib/format.js'
import { useInsightsStore } from '@/stores/overview.js'

/** The numbers that fit this kind of business, set beside the time before. */

const MOST = 3

const props = defineProps({
  companyId: { type: String, required: true },
})

const insights = useInsightsStore()
watch(() => props.companyId, (companyId) => insights.load(companyId), { immediate: true })

const shown = computed(() => insights.data?.insights.slice(0, MOST) ?? [])

/** @param {number} value @param {string} unit */
function text(value, unit) {
  if (unit === 'money') return formatMoney(value, insights.data.currency)
  return unit === 'days' ? formatDays(value) : formatCount(value)
}
</script>

<template>
  <Card class="insights">
    <template #title>
      <h2>How it goes</h2>
    </template>
    <template #content>
      <LoadError
        v-if="insights.error"
        :message="insights.error.message"
        @retry="insights.load(companyId)"
      />
      <p
        v-else-if="!insights.data"
        class="muted"
      >
        Adding up...
      </p>
      <div
        v-else
        class="each"
      >
        <section
          v-for="insight in shown"
          :key="insight.key"
        >
          <h3>{{ insight.label }}</h3>
          <ul v-if="insight.rows.length">
            <li
              v-for="row in insight.rows"
              :key="row.name"
            >
              <span class="name">{{ row.name }}</span>
              <span class="value">{{ text(row.value, insight.unit) }}</span>
              <small
                v-if="row.before !== null || row.note"
                class="muted"
              >
                {{
                  [row.note, row.before !== null && `before: ${text(row.before, insight.unit)}`]
                    .filter(Boolean)
                    .join(' · ')
                }}
              </small>
            </li>
          </ul>
          <p
            v-if="insight.why_not"
            class="muted"
          >
            {{ insight.why_not }}
          </p>
        </section>
      </div>
    </template>
  </Card>
</template>

<style scoped>
.each {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
  gap: 1.25rem 2rem;
}

h3 {
  margin-bottom: 0.375rem;
  font-size: 0.9375rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0 0.75rem;
  padding: 0.375rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.value {
  font-variant-numeric: tabular-nums;
  font-weight: 650;
}

small {
  grid-column: 1 / -1;
}
</style>
