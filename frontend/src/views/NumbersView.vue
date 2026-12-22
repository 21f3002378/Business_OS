<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import {
  askTara,
  fileAsText,
  listExamples,
  listResults,
  latestPriceCheck,
  listSheets,
  lookAtSheet,
  putSheetAway,
  resultOfTask,
  saveSheet,
} from '@/api/analysis.js'
import { addAiPost, listPosts } from '@/api/posts.js'
import LoadError from '@/components/common/LoadError.vue'
import AnswerCard from '@/components/numbers/AnswerCard.vue'
import PriceCheck from '@/components/results/PriceCheck.vue'
import { useSessionStore } from '@/stores/session.js'

/** Ask Tara about the numbers, earlier answers, and the sheets you keep for her. */

const POLL_MS = 2000
const MOST_WAIT_MS = 120000
const POST = 'analyst'

const session = useSessionStore()
const companyId = computed(() => session.currentCompanyId)

const hasTara = ref(null)
const examples = ref([])
const question = ref('')
const working = ref(false)
const stillWorking = ref(false)
const answer = ref(null)
const results = ref([])
const more = ref(false)
const sheets = ref([])
const prices = ref(null)
const problem = ref('')

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

async function load() {
  problem.value = ''
  try {
    const [posts, shown, found, kept, checked] = await Promise.all([
      listPosts(companyId.value),
      listExamples(companyId.value),
      listResults(companyId.value, { limit: 11 }),
      listSheets(companyId.value),
      latestPriceCheck(companyId.value),
    ])
    hasTara.value = posts.posts.some((each) => each.key === POST && each.holder === 'ai')
    examples.value = shown.examples.slice(0, 4)
    more.value = found.results.length > 10
    results.value = found.results.slice(0, 10)
    sheets.value = kept.sheets
    prices.value = checked.result
  } catch (error) {
    problem.value = error.message
  }
}

watch(
  companyId,
  (id) => {
    if (id) load()
  },
  { immediate: true },
)

async function addTara() {
  try {
    await addAiPost(companyId.value, POST)
    await load()
  } catch (error) {
    problem.value = error.message
  }
}

function wait(taskId, since) {
  stop()
  timer = setTimeout(async () => {
    try {
      const { result } = await resultOfTask(companyId.value, taskId)
      if (result) {
        answer.value = result
        working.value = false
        results.value = [result, ...results.value].slice(0, 10)
        return
      }
    } catch (error) {
      problem.value = error.message
      working.value = false
      return
    }
    if (Date.now() - since > MOST_WAIT_MS) {
      working.value = false
      stillWorking.value = true
      return
    }
    wait(taskId, since)
  }, POLL_MS)
}

async function ask(words = question.value) {
  const text = (words || '').trim()
  if (text.length < 3 || working.value) return
  question.value = text
  problem.value = ''
  answer.value = null
  stillWorking.value = false
  working.value = true
  try {
    const { task_id: taskId } = await askTara(companyId.value, text)
    wait(taskId, Date.now())
  } catch (error) {
    working.value = false
    problem.value = error.message
  }
}

async function showMore() {
  const last = results.value[results.value.length - 1]
  const found = await listResults(companyId.value, { limit: 11, before: last?.seq })
  more.value = found.results.length > 10
  results.value = [...results.value, ...found.results.slice(0, 10)]
}

const opened = ref(null)

// --- Sheets -------------------------------------------------------------------------------

const picked = ref(null)
const look = ref(null)
const kinds = ref({})
const sheetName = ref('')
const sheetProblem = ref('')
const sheetBusy = ref(false)
const confirming = ref(null)

async function pick(event) {
  const [file] = event.target.files
  event.target.value = ''
  if (!file) return
  sheetProblem.value = ''
  look.value = null
  sheetBusy.value = true
  try {
    picked.value = { file_name: file.name, content_base64: await fileAsText(file) }
    await seeSheet(null)
    sheetName.value = file.name.replace(/\.[^.]+$/, '').slice(0, 80)
  } catch (error) {
    picked.value = null
    sheetProblem.value = error.message
  } finally {
    sheetBusy.value = false
  }
}

async function seeSheet(sheet) {
  const seen = await lookAtSheet(companyId.value, { ...picked.value, sheet })
  look.value = seen
  kinds.value = Object.fromEntries(seen.columns.map((each) => [each.key, each.kind]))
}

async function keepSheet() {
  sheetBusy.value = true
  sheetProblem.value = ''
  try {
    await saveSheet(companyId.value, {
      ...picked.value,
      sheet: look.value.sheet,
      name: sheetName.value,
      kinds: kinds.value,
    })
    picked.value = look.value = null
    sheets.value = (await listSheets(companyId.value)).sheets
  } catch (error) {
    sheetProblem.value = error.message
  } finally {
    sheetBusy.value = false
  }
}

async function away(sheet) {
  await putSheetAway(companyId.value, sheet.id)
  confirming.value = null
  sheets.value = (await listSheets(companyId.value)).sheets
}

const active = computed(() => sheets.value.filter((each) => each.state === 'active'))
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Numbers and questions</h1>
        <p class="muted">
          Ask about your numbers. Tara reads your records and shows the answer.
        </p>
      </div>
      <RouterLink
        :to="{ name: 'money' }"
        class="link-button"
      >Back to Money</RouterLink>
    </header>

    <LoadError
      v-if="problem && hasTara === null"
      :message="problem"
      @retry="load"
    />
    <template v-else-if="hasTara !== null">
      <div
        v-if="!hasTara"
        class="card add"
      >
        <h2>Tara, the Analyst</h2>
        <p>Tara, the Analyst, answers questions about your numbers.</p>
        <Button
          label="Add Tara"
          @click="addTara"
        />
      </div>

      <div
        v-else
        class="card"
      >
        <form
          class="ask"
          @submit.prevent="ask()"
        >
          <InputText
            v-model="question"
            maxlength="300"
            placeholder="For example: Are my sales going up?"
            aria-label="Your question"
            fluid
          />
          <Button
            type="submit"
            label="Ask"
            :disabled="working || question.trim().length < 3"
          />
        </form>
        <div class="examples">
          <Button
            v-for="text in examples"
            :key="text"
            :label="text"
            severity="secondary"
            size="small"
            rounded
            :disabled="working"
            @click="ask(text)"
          />
        </div>
        <p
          v-if="working"
          class="muted"
          role="status"
        >
          Tara is working it out…
        </p>
        <p
          v-else-if="stillWorking"
          class="muted"
        >
          Tara is still working. Look again in a minute.
        </p>
        <Message
          v-if="problem"
          severity="error"
          :closable="false"
        >
          {{ problem }}
        </Message>
        <AnswerCard
          v-if="answer"
          :result="answer"
          :company-id="companyId"
          :currency="session.currentMembership?.currency"
        />
      </div>

      <div
        v-if="hasTara && results.length"
        class="card"
      >
        <h2>Earlier answers</h2>
        <ul class="earlier">
          <li
            v-for="each in results"
            :key="each.id"
          >
            <button
              type="button"
              class="fold"
              @click="opened = opened === each.id ? null : each.id"
            >
              <strong>{{ each.question }}</strong>
              <span class="muted">{{ each.sentences[0] }}</span>
            </button>
            <AnswerCard
              v-if="opened === each.id"
              :result="each"
              :company-id="companyId"
              :currency="session.currentMembership?.currency"
            />
          </li>
        </ul>
        <Button
          v-if="more"
          label="More"
          severity="secondary"
          text
          @click="showMore"
        />
      </div>

      <div
        v-if="hasTara && prices"
        class="card"
      >
        <h2>Prices</h2>
        <PriceCheck :result="prices" />
      </div>

      <div class="card">
        <h2>Your sheets</h2>
        <p class="muted">
          Keep a CSV or Excel file here, and Tara can answer questions about it. Formulas are never
          run.
        </p>
        <label class="upload">
          <input
            type="file"
            accept=".csv,.xlsx"
            :disabled="sheetBusy"
            @change="pick"
          >
          <span class="link-button">Upload a CSV or Excel file</span>
        </label>
        <Message
          v-if="sheetProblem"
          severity="error"
          :closable="false"
        >
          {{ sheetProblem }}
        </Message>
        <div
          v-if="look"
          class="look"
        >
          <label v-if="look.sheet_names.length > 1">
            Sheet
            <Select
              :model-value="look.sheet"
              :options="look.sheet_names"
              @update:model-value="seeSheet"
            />
          </label>
          <p>{{ look.row_count }} rows. What each column holds:</p>
          <div class="columns">
            <label
              v-for="column in look.columns"
              :key="column.key"
            >
              {{ column.label }}
              <Select
                v-model="kinds[column.key]"
                :options="column.allowed"
              />
            </label>
          </div>
          <div
            class="box"
            tabindex="0"
          >
            <table>
              <tbody>
                <tr
                  v-for="(row, at) in look.rows.slice(0, 5)"
                  :key="at"
                >
                  <td
                    v-for="(value, c) in row"
                    :key="c"
                  >
                    {{ value }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <Message
            v-for="line in look.problems"
            :key="line"
            severity="warn"
            :closable="false"
          >
            {{ line }}
          </Message>
          <label>
            Name
            <InputText
              v-model="sheetName"
              maxlength="80"
              fluid
            />
          </label>
          <Button
            label="Save as a sheet"
            :disabled="sheetBusy || !sheetName.trim()"
            @click="keepSheet"
          />
        </div>
        <ul
          v-if="active.length"
          class="sheets"
        >
          <li
            v-for="sheet in active"
            :key="sheet.id"
          >
            <span>
              <strong>{{ sheet.name }}</strong>
              <span class="muted"> {{ sheet.row_count }} rows</span>
            </span>
            <span v-if="confirming === sheet.id">
              Put it away?
              <Button
                label="Yes, put away"
                size="small"
                severity="danger"
                @click="away(sheet)"
              />
              <Button
                label="No"
                size="small"
                severity="secondary"
                text
                @click="confirming = null"
              />
            </span>
            <Button
              v-else
              label="Put away"
              size="small"
              severity="secondary"
              text
              @click="confirming = sheet.id"
            />
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  padding: 1.25rem;
  margin-bottom: 1rem;
  background: var(--p-content-background, #fff);
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.75rem;
}
h2 {
  margin: 0;
  font-size: 1.1rem;
}
.ask {
  display: flex;
  gap: 0.75rem;
}
.examples {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.earlier,
.sheets {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.fold {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  width: 100%;
  text-align: left;
  background: none;
  border: 0;
  padding: 0.4rem 0;
  cursor: pointer;
  font: inherit;
}
.sheets li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}
.upload input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
}
.upload .link-button {
  cursor: pointer;
}
.look,
.columns {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.columns {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
}
.look label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.box {
  overflow: auto;
  max-height: 10rem;
}
.box td {
  padding: 0.25rem 0.6rem;
  white-space: nowrap;
}
@media (max-width: 600px) {
  .ask {
    flex-direction: column;
  }
}
</style>
