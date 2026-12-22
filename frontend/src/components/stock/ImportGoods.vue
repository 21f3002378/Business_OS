<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, onMounted, ref, shallowRef, useId, watch } from 'vue'

import { listImports, lookAtGoods, saveGoods, undoImport } from '@/api/importing.js'
import { formatDay, formatMoney } from '@/lib/format.js'

/** Goods, stock, sellers and prices from a table: paste, look, save, and undo. */

const props = defineProps({
  companyId: { type: String, required: true },
  kind: { type: String, required: true },
})

const EXAMPLES = {
  goods: 'Name\tUnit\tPrice\nLavender candle\tpcs\t450\nSoy wax\tkg\t',
  stock: 'Name\tCount\tDay\nLavender candle\t24\t1/12/2026\nSoy wax\t18.5\t',
  sellers: 'Name\tPhone\tWhat they sell\nWax House\t98765 43210\tSoy wax, jars',
  prices: 'Name\tUnit\tPrice\nLavender candle\t\t480\nRose candle\tpcs\t420',
}
const ASKS = {
  goods: 'The first line says what each column is: Name, Unit (pcs, kg, g, l or ml) and Price.',
  stock: 'The goods must be there first. Columns: Name, Count and, if you like, the Day.',
  sellers: 'Columns: Name, Phone and what they sell. Only the name is needed.',
  prices: 'Columns: Name and Price. A good that is new also needs its Unit.',
}
const ACTIONS = { new: 'New', same: 'Here already', changes: 'Price changes' }

const textId = useId()
const text = ref('')
const look = shallowRef(null)
const saved = shallowRef(null)
const batches = ref([])
const sending = ref(null)
const error = ref('')

watch(() => [props.companyId, props.kind], startOver)
onMounted(loadBatches)

function startOver() {
  text.value = ''
  look.value = saved.value = null
  error.value = ''
  loadBatches()
}

async function loadBatches() {
  try {
    batches.value = (await listImports(props.companyId)).batches
  } catch {
    batches.value = []
  }
}

/** @param {'look' | 'save'} name */
async function send(name) {
  if (sending.value) return
  if (!text.value.trim()) {
    error.value = 'Paste your table first.'
    return
  }
  sending.value = name
  error.value = ''
  try {
    const answer = await (name === 'look' ? lookAtGoods : saveGoods)(
      props.companyId,
      props.kind,
      text.value,
    )
    if (name === 'look') look.value = answer
    else {
      saved.value = answer
      look.value = null
      await loadBatches()
    }
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = null
  }
}

async function undo(batch) {
  if (sending.value) return
  sending.value = batch.id
  error.value = ''
  try {
    await undoImport(props.companyId, batch.id)
    await loadBatches()
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = null
  }
}

const money = (amount) => formatMoney(amount, look.value?.currency)
const nothingNew = computed(() => look.value && !look.value.new)
const counted = (number, one, many) => `${number} ${number === 1 ? one : many}`
const detail = (line) =>
  [
    line.unit,
    line.price_minor ? money(line.price_minor) : null,
    line.count ? `${line.count}${line.on ? ` on ${formatDay(line.on)}` : ''}` : null,
    line.phone,
    line.what,
  ]
    .filter(Boolean)
    .join(' · ')
</script>

<template>
  <div class="goods">
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <template v-if="saved">
      <Message severity="success">
        <template v-if="saved.batch">
          Saved: {{ saved.batch.summary }}. You can take it back below.
        </template>
        <template v-else>
          Everything was here already, so nothing was saved.
        </template>
      </Message>
      <Button
        label="Bring in another table"
        severity="secondary"
        outlined
        class="start"
        @click="startOver"
      />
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
        <strong>{{ counted(look.new, 'line is', 'lines are') }} new or changed.</strong>
        Is this right? Please look at the prices and the numbers.
      </p>

      <ul
        v-if="look.lines.length"
        class="lines"
      >
        <li
          v-for="line in look.lines"
          :key="line.line"
        >
          <span class="muted">{{ line.line }}</span>
          <span>
            {{ line.name }}
            <small class="muted details">{{ detail(line) }}</small>
          </span>
          <small class="state">
            {{ ACTIONS[line.action] }}
            <template v-if="line.action === 'changes'">
              : {{ line.old_price_minor ? money(line.old_price_minor) : 'no price' }} →
              {{ money(line.price_minor) }}
            </template>
          </small>
        </li>
      </ul>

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
          rows="8"
          class="table-text"
          spellcheck="false"
          :placeholder="EXAMPLES[kind]"
        />
        <small class="field-help">{{ ASKS[kind] }} Looking at it saves nothing.</small>
      </div>
      <div class="buttons">
        <Button
          type="submit"
          label="Look at it"
          :loading="sending === 'look'"
        />
      </div>
    </form>

    <section
      v-if="batches.length"
      class="earlier"
    >
      <h2>Earlier imports</h2>
      <ul class="lines">
        <li
          v-for="batch in batches"
          :key="batch.id"
        >
          <span class="muted">{{ formatDay(batch.created_at.slice(0, 10)) }}</span>
          <span>
            {{ batch.summary }} <small class="muted">({{ batch.kind }})</small>
          </span>
          <Button
            v-if="batch.status === 'saved'"
            label="Undo this import"
            size="small"
            severity="secondary"
            text
            :loading="sending === batch.id"
            @click="undo(batch)"
          />
          <small
            v-else
            class="muted"
          >Taken back</small>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.goods {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.problems {
  margin: 0.5rem 0 0;
  padding-left: 1.125rem;
}

.details {
  display: block;
}

.lines {
  list-style: none;
  margin: 0;
  padding: 0;
}

.lines li {
  display: grid;
  grid-template-columns: 6rem 1fr auto;
  gap: 0.5rem;
  align-items: center;
  padding: 0.375rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}

.table-text {
  font-family: ui-monospace, Consolas, monospace;
  font-size: 0.875rem;
  white-space: pre;
  overflow-x: auto;
}

.start {
  align-self: flex-start;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
