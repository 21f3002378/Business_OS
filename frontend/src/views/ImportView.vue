<script setup>
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, ref, shallowRef, useId, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { lookAtTable, saveTable } from '@/api/importing.js'
import ImportGoods from '@/components/stock/ImportGoods.vue'
import { formatDay, formatMoney } from '@/lib/format.js'
import { readTable } from '@/lib/readFile.js'
import { useSessionStore } from '@/stores/session.js'

/** The owner brings in customers and unpaid bills: paste, look, save. */

const EXAMPLE = [
  ['Name', 'Phone', 'Amount', 'Bill date', 'Bill number'],
  ['Sharma Store', '98765 43210', '1,20,000.50', '5/3/2026', '101'],
  ['Hotel Lotus', '', '45,000', '1/12/2026', '102'],
]

const session = useSessionStore()
const textId = useId()
const fileId = useId()

const KINDS = [
  { key: 'bills', label: 'Customers and bills' },
  { key: 'goods', label: 'Goods' },
  { key: 'stock', label: 'Stock' },
  { key: 'sellers', label: 'Sellers' },
  { key: 'prices', label: 'Prices' },
]
const kind = ref('bills')

const companyId = computed(() => session.currentCompanyId)
const isSample = computed(() => session.currentMembership?.is_sample ?? true)

const text = ref('')
/** What the server understood of exactly this text. */
const look = shallowRef(null)
const saved = shallowRef(null)
/** 'look' or 'save' while the server works on it. */
const sending = ref(null)
const error = ref('')

watch(companyId, startOver)

function startOver() {
  text.value = ''
  look.value = saved.value = null
  error.value = ''
}

/** @param {'look' | 'save'} name */
async function send(name) {
  if (sending.value) return
  if (!text.value.trim()) {
    error.value = 'Paste your table first, or choose a file.'
    return
  }
  const company = companyId.value
  sending.value = name
  error.value = ''
  try {
    const answer = await (name === 'look' ? lookAtTable : saveTable)(company, text.value)
    if (company !== companyId.value) return
    if (name === 'look') look.value = answer
    else {
      saved.value = answer
      look.value = null
    }
  } catch (e) {
    if (company === companyId.value) error.value = e.message
  } finally {
    sending.value = null
  }
}

async function chooseFile(event) {
  const [file] = event.target.files
  // The same file can be chosen again after it was corrected
  event.target.value = ''
  if (!file) return
  error.value = ''
  try {
    text.value = await readTable(file)
  } catch (e) {
    error.value = e.message
    return
  }
  send('look')
}

const money = (amount) => formatMoney(amount, look.value?.currency ?? saved.value?.currency)
const counted = (number, one, many) => `${number} ${number === 1 ? one : many}`
const used = computed(() => look.value?.columns.filter((column) => column.label) ?? [])
const leftOut = computed(
  () => look.value?.columns.filter((column) => !column.label && column.written) ?? [],
)
const nothingNew = computed(() => look.value && !look.value.new_customers && !look.value.new_bills)

/** @param {import('@/api/importing.js').ImportLine} line */
function stateOf(line) {
  if (line.bill_is_new) return line.customer_is_new ? 'New customer, new bill' : 'New bill'
  if (line.customer_is_new) return 'New customer'
  return 'Here already'
}
</script>

<template>
  <section class="page">
    <header>
      <h1>Bring in your records</h1>
      <p class="muted">
        Copy the table from Excel or Google Sheets and paste it here. You see everything before it is
        saved.
      </p>
    </header>

    <nav
      v-if="!isSample"
      class="kinds"
      aria-label="What to bring in"
    >
      <Button
        v-for="each in KINDS"
        :key="each.key"
        :label="each.label"
        size="small"
        :severity="kind === each.key ? undefined : 'secondary'"
        :outlined="kind !== each.key"
        :aria-pressed="kind === each.key"
        @click="kind = each.key"
      />
    </nav>

    <ImportGoods
      v-if="!isSample && kind !== 'bills'"
      :key="`${companyId}-${kind}`"
      :company-id="companyId"
      :kind="kind"
    />

    <Message
      v-else-if="isSample"
      severity="info"
    >
      This is a sample company. What is in it may be sent to an AI service, so real customers do not
      belong here. Choose or create your real company first.
    </Message>

    <template v-else-if="saved">
      <Message severity="success">
        Saved: {{ counted(saved.new_customers, 'new customer', 'new customers') }} and
        {{ counted(saved.new_bills, 'new bill', 'new bills') }}<template v-if="saved.new_bills">
          over {{ money(saved.total_minor) }}
        </template>.
      </Message>
      <div class="buttons">
        <RouterLink
          :to="{ name: 'money' }"
          class="link-button"
        >
          See the bills on the page Money
        </RouterLink>
        <button
          type="button"
          class="link-button"
          @click="startOver"
        >
          Bring in another table
        </button>
      </div>
    </template>

    <template v-else-if="look">
      <Message
        v-if="look.problems.length"
        severity="warn"
      >
        <p>
          Nothing can be saved yet. Please correct
          {{ counted(look.problems.length, 'thing', 'things') }} in your table, and bring it in again:
        </p>
        <ul class="problems">
          <li
            v-for="(problem, index) in look.problems"
            :key="index"
          >
            <strong>Line {{ problem.line }}:</strong> {{ problem.text }}
          </li>
        </ul>
      </Message>
      <Message
        v-else-if="nothingNew"
        severity="info"
      >
        Everything in this table is here already. There is nothing to save.
      </Message>
      <p v-else>
        <strong>
          {{ counted(look.new_customers, 'new customer', 'new customers') }},
          {{ counted(look.new_bills, 'new bill', 'new bills') }}
          <template v-if="look.new_bills">over {{ money(look.total_minor) }}</template>.
        </strong>
        Is this right? Please look at the amounts and the dates.
      </p>

      <p class="muted">
        Used:
        {{ used.map(({ written, label }) => (written === label ? label : `${written} as “${label}”`)).join(', ') }}.
        <template v-if="leftOut.length">
          Left out: {{ leftOut.map(({ written }) => written).join(', ') }}.
        </template>
      </p>

      <DataTable
        v-if="look.lines.length"
        :value="look.lines"
        data-key="line"
        size="small"
        class="panel"
        :paginator="look.lines.length > 25"
        :rows="25"
      >
        <Column header="Line">
          <template #body="{ data }">
            <span class="muted">{{ data.line }}</span>
          </template>
        </Column>
        <Column header="Customer">
          <template #body="{ data }">
            {{ data.name }}
            <small class="muted details">{{ [data.phone, data.email].filter(Boolean).join(' · ') }}</small>
            <small class="muted details">{{ stateOf(data) }}</small>
          </template>
        </Column>
        <Column header="Bill">
          <template #body="{ data }">
            <template v-if="data.amount_minor">
              {{ data.reference ?? 'Without a number' }}
              <small class="muted details">
                {{ formatDay(data.on) }}{{ data.what ? ` · ${data.what}` : '' }}
              </small>
            </template>
            <span
              v-else
              class="muted"
            >Owes nothing</span>
          </template>
        </Column>
        <Column
          header="Still to pay"
          header-class="right"
          body-class="right"
        >
          <template #body="{ data }">
            <span
              v-if="data.amount_minor"
              class="amount"
            >{{ money(data.amount_minor) }}</span>
          </template>
        </Column>
      </DataTable>

      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          v-if="!look.problems.length && !nothingNew"
          label="Save all of it"
          :loading="sending === 'save'"
          @click="send('save')"
        />
        <Button
          label="Back to the table"
          severity="secondary"
          outlined
          :disabled="sending !== null"
          @click="look = null"
        />
      </div>
    </template>

    <form
      v-else
      class="form"
      @submit.prevent="send('look')"
    >
      <div class="field">
        <label :for="textId">Your table</label>
        <Textarea
          :id="textId"
          v-model="text"
          rows="10"
          class="table-text"
          spellcheck="false"
        />
        <small class="field-help">
          The first line says what each column is. Only the name is needed. An amount needs the date of
          the bill, with the day first. One line for each bill.
        </small>
      </div>
      <div class="example">
        <small class="field-help">For example:</small>
        <table>
          <tbody>
            <tr
              v-for="(row, index) in EXAMPLE"
              :key="index"
            >
              <component
                :is="index ? 'td' : 'th'"
                v-for="cell in row"
                :key="cell"
              >
                {{ cell }}
              </component>
            </tr>
          </tbody>
        </table>
      </div>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="submit"
          label="Look at it"
          :loading="sending === 'look'"
        />
        <span class="file">
          <label :for="fileId">or choose a CSV file:</label>
          <input
            :id="fileId"
            type="file"
            accept=".csv,.tsv,.txt,text/csv"
            :disabled="sending !== null"
            @change="chooseFile"
          >
        </span>
      </div>
      <small class="field-help">Looking at it saves nothing, and no AI reads it.</small>
    </form>
  </section>
</template>

<style scoped>
.page {
  min-width: 0;
  max-width: 100%;
}

.example,
.table-text {
  max-width: 100%;
}

.kinds {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.problems {
  margin: 0.5rem 0 0;
  padding-left: 1.125rem;
}

.details {
  display: block;
}

.table-text {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 0.875rem;
  white-space: pre;
  overflow-x: auto;
}

.example {
  overflow-x: auto;
}

.example table {
  margin-top: 0.25rem;
  border-collapse: collapse;
  font-size: 0.875rem;
}

.example th,
.example td {
  padding: 0.25rem 0.75rem;
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
  text-align: left;
  white-space: nowrap;
}

.buttons {
  gap: 0.75rem 1rem;
}

.file {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.5rem;
}
</style>
