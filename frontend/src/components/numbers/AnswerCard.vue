<script setup>
import Button from 'primevue/button'
import { computed, ref } from 'vue'

import { excelUrl } from '@/api/analysis.js'
import AnalysisChart from '@/components/numbers/AnalysisChart.vue'
import AnalysisTable from '@/components/numbers/AnalysisTable.vue'

const props = defineProps({
  /** An AnalysisResult. */
  result: { type: Object, required: true },
  companyId: { type: String, required: true },
  currency: { type: String, default: 'INR' },
})

// The table is always one press away: a chart is never the only way to read the numbers
const asTable = ref(false)
const answered = computed(() => props.result.state === 'answered')
const hasChart = computed(() => answered.value && props.result.chart?.type !== 'table')
</script>

<template>
  <article class="answer">
    <p class="question">
      {{ result.question }}
    </p>
    <p
      v-for="(line, at) in result.sentences"
      :key="at"
      class="sentence"
    >
      {{ line }}
    </p>
    <template v-if="answered">
      <AnalysisChart
        v-if="!asTable || !hasChart"
        :spec="result.chart"
        :columns="result.table_columns"
        :rows="result.table_rows"
        :currency="currency"
      />
      <AnalysisTable
        v-else
        :columns="result.table_columns"
        :rows="result.table_rows"
        :currency="currency"
      />
      <div class="actions">
        <Button
          v-if="hasChart"
          :label="asTable ? 'Show the chart' : 'Show as a table'"
          severity="secondary"
          text
          size="small"
          @click="asTable = !asTable"
        />
        <a
          class="link-button"
          :href="excelUrl(companyId, result.id)"
          download
        >Download as Excel</a>
      </div>
      <p
        v-if="result.plain"
        class="muted small"
      >
        These sentences were written by the software, not by Tara.
      </p>
    </template>
  </article>
</template>

<style scoped>
.answer {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.question {
  margin: 0;
  font-weight: 600;
}
.sentence {
  margin: 0;
  font-size: 1.05rem;
  line-height: 1.5;
}
.actions {
  display: flex;
  gap: 1rem;
  align-items: center;
  flex-wrap: wrap;
}
.small {
  font-size: 0.85rem;
}
</style>
