<script setup>
import Card from 'primevue/card'
import { watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import StatTile from '@/components/common/StatTile.vue'
import { formatCount, formatDays, formatMoney } from '@/lib/format.js'
import { useStreamStore } from '@/stores/live.js'
import { useOverviewStore } from '@/stores/overview.js'

const props = defineProps({
  companyId: { type: String, required: true },
})

const overview = useOverviewStore()

watch(() => props.companyId, (companyId) => overview.load(companyId), { immediate: true })

/** Words that are said or written change no number. */
const NO_NUMBER = ['chat', 'talk']
const stream = useStreamStore()
watch(
  () => stream.change,
  (change) => {
    if (!change.what.length || change.what.some((kind) => !NO_NUMBER.includes(kind))) {
      overview.load(props.companyId)
    }
  },
)

/** @param {import('@/api/overview.js').KeyNumber} number */
function text({ value, unit }) {
  if (value === null) return null
  if (unit === 'money') return formatMoney(value, overview.data.currency)
  return unit === 'days' ? formatDays(value) : formatCount(value)
}
</script>

<template>
  <Card class="key-numbers">
    <template #title>
      <h2>Key numbers</h2>
    </template>
    <template #content>
      <LoadError
        v-if="overview.error"
        :message="overview.error.message"
        @retry="overview.load(companyId)"
      />
      <p
        v-else-if="!overview.data"
        class="muted"
      >
        Loading the numbers...
      </p>
      <p
        v-else-if="!overview.data.key_numbers.length"
        class="muted"
      >
        There are no numbers for this kind of business yet.
      </p>
      <dl
        v-else
        class="numbers"
      >
        <StatTile
          v-for="number in overview.data.key_numbers"
          :key="number.key"
          :label="number.label"
          :value="text(number)"
          :note="number.note"
        />
      </dl>
    </template>
  </Card>
</template>

<style scoped>
.key-numbers {
  height: 100%;
}

.numbers {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 11rem), 1fr));
  gap: 1rem 1.5rem;
  margin: 0;
}
</style>
