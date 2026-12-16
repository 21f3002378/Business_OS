<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, onMounted, ref } from 'vue'

import {
  choosePieceOwner,
  getPieces,
  givePieces,
  savePieces,
  splitJob,
} from '@/api/clientWork.js'
import { takeStep } from '@/api/people.js'
import { formatDay } from '@/lib/format.js'

/**
 * The work of one job in pieces: the plan that the owner reads (and gives with a yes), and then
 * the board with four columns. Moving a card is the person's own step, with the same buttons
 * for mouse, fingers and keys.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  quoteId: { type: String, required: true },
})

const COLUMNS = [
  { key: 'todo', label: 'To do', states: ['given'] },
  { key: 'doing', label: 'Doing', states: ['started', 'sent_back'] },
  { key: 'check', label: 'To check', states: ['handed_in'] },
  { key: 'done', label: 'Done', states: ['done'] },
]
/** The step that moves a card on, by the column it is in. */
const NEXT = { todo: [['start', 'Start']], doing: [['hand_in', 'Hand in']], check: [['accept', 'Accept']] }

const found = ref(null)
const error = ref('')
const busy = ref('')
const words = ref('')
const asked = ref(false)
const writing = ref(false)
const rows = ref([{ title: '', days: 1 }])
const sendingBack = ref(null)
const backNote = ref('')

const planned = computed(() => found.value?.pieces.filter((each) => each.status === 'planned') ?? [])
const given = computed(() => found.value?.pieces.filter((each) => each.status !== 'planned') ?? [])
const columns = computed(() =>
  COLUMNS.map((column) => ({
    ...column,
    cards: given.value.filter((each) => column.states.includes(each.work_status ?? 'given')),
  })),
)

async function load() {
  try {
    found.value = await getPieces(props.companyId, props.quoteId)
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)

/**
 * @param {string} name
 * @param {() => Promise<any>} work
 */
async function run(name, work) {
  if (busy.value) return
  busy.value = name
  error.value = ''
  try {
    await work()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}

const split = () =>
  run('split', async () => {
    await splitJob(props.companyId, props.quoteId, words.value)
    asked.value = true
  })
const give = () => run('give', () => givePieces(props.companyId, props.quoteId))
const choose = (piece, personId) =>
  run('choose', () => choosePieceOwner(props.companyId, props.quoteId, piece.id, personId || null))
const save = () =>
  run('save', async () => {
    await savePieces(
      props.companyId,
      props.quoteId,
      rows.value
        .filter((each) => each.title.trim())
        .map((each, number) => ({
          title: each.title.trim(),
          days: each.days,
          // A piece after another one, the way the owner wrote them in a row
          after: each.after ? number : null,
        })),
    )
    writing.value = false
  })
const step = (card, name, note) =>
  run(card.id, async () => {
    await takeStep(props.companyId, card.task_id, name, note)
    sendingBack.value = null
    backNote.value = ''
  })
const addRow = () => rows.value.push({ title: '', days: 1 })
</script>

<template>
  <section
    class="board"
    aria-label="The work of this job"
  >
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <template v-if="found && !given.length">
      <p
        v-if="!planned.length"
        class="muted"
      >
        No pieces yet. Split the job so that every piece has a person and a date.
      </p>
      <ol
        v-else
        class="plan"
        aria-label="The plan"
      >
        <li
          v-for="piece in planned"
          :key="piece.id"
        >
          <strong>{{ piece.title }}</strong>
          <small class="muted">
            {{ piece.days }} working days · {{ formatDay(piece.starts_on) }} to
            {{ formatDay(piece.due_on) }}
            <template v-if="piece.skill"> · needs {{ piece.skill }}</template>
          </small>
          <label>
            <span class="muted">Who does it</span>
            <select
              :value="piece.person_id ?? ''"
              :aria-label="`Who does ${piece.title}`"
              @change="choose(piece, $event.target.value)"
            >
              <option value="">Choose a person</option>
              <option
                v-for="person in found.people"
                :key="person.id"
                :value="person.id"
              >
                {{ person.name }}, {{ person.title }}
              </option>
            </select>
          </label>
        </li>
      </ol>

      <div class="buttons">
        <Button
          v-if="planned.length"
          label="Yes, give the work"
          :loading="busy === 'give'"
          :disabled="Boolean(busy)"
          @click="give"
        />
        <Button
          v-if="found.can_split && !writing"
          :label="planned.length ? 'Split again' : 'Split the job'"
          severity="secondary"
          outlined
          :loading="busy === 'split'"
          :disabled="Boolean(busy)"
          @click="split"
        />
        <Button
          v-if="!writing"
          label="Write the pieces myself"
          severity="secondary"
          text
          @click="writing = true"
        />
      </div>
      <label
        v-if="found.can_split && !writing"
        class="wish"
      >
        <span class="muted">What else should be done? (optional)</span>
        <InputText
          v-model="words"
          maxlength="1000"
          aria-label="What else should be done"
        />
      </label>
      <p
        v-if="asked"
        role="status"
        class="muted"
      >
        Asked. The plan appears here when it is ready; nobody gets work before your yes.
        <button
          type="button"
          class="link-button"
          @click="load"
        >
          Look again
        </button>
      </p>

      <form
        v-if="writing"
        class="write"
        @submit.prevent="save"
      >
        <div
          v-for="(row, number) in rows"
          :key="number"
          class="row"
        >
          <InputText
            v-model="row.title"
            :aria-label="`Piece ${number + 1}`"
            maxlength="120"
            placeholder="What is done"
          />
          <InputNumber
            v-model="row.days"
            :aria-label="`Days of piece ${number + 1}`"
            :min="1"
            :max="60"
            show-buttons
          />
          <label v-if="number > 0">
            <input
              v-model="row.after"
              type="checkbox"
            >
            after the one above
          </label>
        </div>
        <div class="buttons">
          <Button
            type="button"
            label="One more piece"
            severity="secondary"
            text
            :disabled="rows.length >= 15"
            @click="addRow"
          />
          <Button
            type="submit"
            label="Save the plan"
            :loading="busy === 'save'"
          />
          <Button
            type="button"
            label="Cancel"
            severity="secondary"
            text
            @click="writing = false"
          />
        </div>
      </form>
    </template>

    <div
      v-else-if="found"
      class="columns"
    >
      <section
        v-for="column in columns"
        :key="column.key"
        class="column"
        :aria-label="column.label"
      >
        <h4>{{ column.label }} <small class="muted">{{ column.cards.length }}</small></h4>
        <article
          v-for="card in column.cards"
          :key="card.id"
          class="card"
        >
          <strong>{{ card.title }}</strong>
          <small class="muted">{{ card.person_name }} · by {{ formatDay(card.due_on) }}</small>
          <Tag
            v-if="card.late"
            value="Late"
            severity="danger"
          />
          <div
            v-if="NEXT[column.key]"
            class="buttons"
          >
            <Button
              v-for="[name, label] in NEXT[column.key]"
              :key="name"
              :label="label"
              size="small"
              :loading="busy === card.id"
              :disabled="Boolean(busy)"
              @click="step(card, name)"
            />
            <Button
              v-if="column.key === 'check'"
              label="Send back"
              size="small"
              severity="secondary"
              outlined
              @click="sendingBack = card.id"
            />
          </div>
          <form
            v-if="sendingBack === card.id"
            class="back"
            @submit.prevent="step(card, 'send_back', backNote)"
          >
            <InputText
              v-model="backNote"
              maxlength="1000"
              aria-label="What is to be done better"
              placeholder="What is to be done better"
            />
            <Button
              type="submit"
              label="Send"
              size="small"
              :disabled="!backNote.trim() || Boolean(busy)"
            />
          </form>
        </article>
      </section>
    </div>
  </section>
</template>

<style scoped>
.board {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.plan {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.plan li,
.card {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.625rem 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
}

.columns {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
  gap: 0.75rem;
}

.column {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.row,
.back {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.write {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.wish {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
</style>
