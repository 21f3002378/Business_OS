<script setup>
import Message from 'primevue/message'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import AnalysisChart from '@/components/numbers/AnalysisChart.vue'
import AnalysisTable from '@/components/numbers/AnalysisTable.vue'
import ExportUpload from '@/components/social/ExportUpload.vue'
import { formatDay } from '@/lib/format.js'
import { useSessionStore } from '@/stores/session.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * **Numbers**: add an export of a platform, then "What worked": code's lines (Zoya's next plan
 * reads them) and the charts of the Analyst's functions, worked out with no AI (D290).
 */

const POLL_MS = 3000
const MOST_WAIT_MS = 60000

const social = useSocialStore()
const session = useSessionStore()
const currency = computed(() => session.currentMembership?.currency ?? 'INR')

const problem = ref('')
const reading = ref(false)
const stillReading = ref(false)

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

const numbers = computed(() => social.numbers)

async function load() {
  problem.value = ''
  try {
    await social.loadNumbers()
  } catch (error) {
    problem.value = error.message
  }
}
onMounted(load)

/** The rows are read a moment after Save: ask again until this export is there. */
function wait(sheetId, since) {
  stop()
  timer = setTimeout(async () => {
    try {
      const found = await social.loadNumbers()
      const read = found.exports.find((each) => each.sheet_id === sheetId)
      if (read && read.rows > 0) {
        reading.value = false
        return
      }
    } catch (error) {
      reading.value = false
      problem.value = error.message
      return
    }
    if (Date.now() - since > MOST_WAIT_MS) {
      reading.value = false
      stillReading.value = true
      return
    }
    wait(sheetId, since)
  }, POLL_MS)
}

function saved(kept) {
  stillReading.value = false
  reading.value = true
  wait(kept.sheet_id, Date.now())
}

const hasChart = (answer) => answer.chart && answer.chart.type !== 'table'
</script>

<template>
  <div class="what-worked">
    <LoadError
      v-if="problem && !numbers"
      :message="problem"
      @retry="load"
    />
    <p
      v-else-if="!numbers"
      class="muted"
    >
      Loading the numbers...
    </p>
    <template v-else>
      <section class="card">
        <h3>Add an export</h3>
        <p class="muted">
          Export the numbers of your posts from YouTube, Instagram or LinkedIn, and add the file
          here. The app reads them; it never logs in to your accounts.
        </p>
        <ExportUpload
          :hints="numbers.hints"
          @saved="saved"
        />
        <p
          v-if="reading"
          class="muted"
          role="status"
        >
          Reading the export…
        </p>
        <p
          v-else-if="stillReading"
          class="muted"
          role="status"
        >
          Still reading. Look again in a minute.
        </p>
        <ul
          v-if="numbers.exports.length"
          class="exports"
        >
          <li
            v-for="each in numbers.exports"
            :key="each.sheet_id"
          >
            <strong>{{ each.platform_name }}</strong>
            <span class="muted">
              · {{ each.rows }} rows read, {{ each.matched }} of them our posts
              <template v-if="each.created_at">
                · {{ formatDay(each.created_at.slice(0, 10)) }}
              </template>
            </span>
          </li>
        </ul>
      </section>

      <section>
        <h3>What worked</h3>
        <p
          v-if="!numbers.lines.length && !numbers.answers.length"
          class="muted"
        >
          Nothing yet. Add an export, and what worked appears here a minute later.
        </p>
        <ul
          v-if="numbers.lines.length"
          class="lines"
        >
          <li
            v-for="line in numbers.lines"
            :key="line"
          >
            {{ line }}
          </li>
        </ul>
        <p
          v-if="numbers.lines.length"
          class="muted small"
        >
          Zoya reads these lines when she plans the next month.
        </p>
      </section>

      <article
        v-for="answer in numbers.answers"
        :key="answer.result_id"
        class="card answer"
      >
        <h4>{{ answer.question }}</h4>
        <p
          v-for="(line, at) in answer.sentences"
          :key="at"
        >
          {{ line }}
        </p>
        <AnalysisChart
          v-if="hasChart(answer)"
          :spec="answer.chart"
          :columns="answer.columns"
          :rows="answer.rows"
          :currency="currency"
        />
        <AnalysisTable
          v-else-if="answer.columns?.length"
          :columns="answer.columns"
          :rows="answer.rows"
          :currency="currency"
        />
      </article>

      <Message
        v-if="problem"
        severity="error"
        :closable="false"
      >
        {{ problem }}
      </Message>
    </template>
  </div>
</template>

<style scoped>
.what-worked {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}
p {
  margin: 0;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1.1rem;
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.75rem;
  background: var(--p-content-background, #fff);
  min-width: 0;
}
h3 {
  margin: 0 0 0.5rem;
  font-size: 1.05rem;
}
.card h3 {
  margin: 0;
}
h4 {
  margin: 0;
  font-size: 1rem;
}
.exports,
.lines {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.lines li {
  padding: 0.6rem 0.8rem;
  border-left: 3px solid var(--p-primary-color);
  background: var(--p-surface-50, #fafafa);
  border-radius: 0.35rem;
}
.small {
  margin-top: 0.4rem;
  font-size: 0.85rem;
}
</style>
