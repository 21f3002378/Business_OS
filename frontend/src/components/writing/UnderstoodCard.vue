<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { lookAtWritten, saveWritten, undoWritten } from '@/api/writing.js'
import { t } from '@/lib/i18n.js'
import { thingsToSave } from '@/lib/writing.js'
import { useOverviewStore } from '@/stores/overview.js'

/**
 * What was understood, in words, before anything is saved. The owner answers what code cannot
 * decide, presses Save, and can take it back. Nothing is saved by looking.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** @type {import('vue').PropType<{ group_id: string, words: string | null, things: import('@/api/writing.js').Card[] }>} */
  card: { type: Object, required: true },
})
const emit = defineEmits(['saved', 'undone', 'discard'])
// Cash and stock change with a save or an undo; also when the live line is down
const overview = useOverviewStore()

const things = ref(props.card.things)
/** What was answered, by the place of the thing. */
const answers = ref({})
/** A card that was saved before comes back with what was saved. */
const wasSaved = (card) => (card.saved?.length ? card.saved : null)
const state = ref(wasSaved(props.card) ? 'saved' : 'looking') // looking | saving | saved
const saved = ref(wasSaved(props.card) ?? [])
const error = ref('')
const looking = ref(false)

watch(
  () => props.card,
  (card) => {
    things.value = card.things
    answers.value = {}
    state.value = wasSaved(card) ? 'saved' : 'looking'
    saved.value = wasSaved(card) ?? []
    error.value = ''
  },
)

const ready = computed(() => things.value.every((thing) => thing.ready))

/** An answer changes what is understood: look again with it. */
async function answer(at, key, value) {
  answers.value = { ...answers.value, [at]: { ...answers.value[at], [key]: value } }
  looking.value = true
  error.value = ''
  try {
    const { cards } = await lookAtWritten(
      props.companyId,
      things.value.map((thing, place) => ({
        kind: thing.kind,
        data: thing.data,
        answers: answers.value[place] ?? {},
      })),
    )
    things.value = cards
  } catch (e) {
    error.value = e.message
  } finally {
    looking.value = false
  }
}

async function save() {
  if (state.value === 'saving' || !ready.value) return
  state.value = 'saving'
  error.value = ''
  try {
    const result = await saveWritten(props.companyId, {
      group_id: props.card.group_id,
      sentence: props.card.words ?? null,
      things: thingsToSave({ things: things.value }, answers.value),
    })
    saved.value = result.items
    state.value = 'saved'
    overview.load(props.companyId)
    emit('saved', result.items)
  } catch (e) {
    error.value = e.message
    state.value = 'looking'
  }
}

const undoing = ref(null)
const because = ref('')
const undoBusy = ref(false)

function askWhy(item) {
  undoing.value = item.id
  because.value = ''
}

async function undo(item) {
  if (undoBusy.value || !because.value.trim()) return
  undoBusy.value = true
  error.value = ''
  try {
    const done = await undoWritten(props.companyId, item.id, because.value.trim())
    saved.value = saved.value.map((each) => (each.id === done.id ? done : each))
    undoing.value = null
    overview.load(props.companyId)
    emit('undone', done)
  } catch (e) {
    error.value = e.message
  } finally {
    undoBusy.value = false
  }
}
</script>

<template>
  <section
    class="card"
    aria-label="What I understood"
  >
    <template v-if="state !== 'saved'">
      <ul class="things">
        <li
          v-for="(thing, at) in things"
          :key="at"
          class="thing"
        >
          <p
            v-if="thing.sentence"
            class="sentence"
          >
            {{ thing.words ?? thing.sentence }}
          </p>
          <ul
            v-if="thing.changes?.length"
            class="changes"
            :aria-label="t('change.title')"
          >
            <li
              v-for="change in thing.changes"
              :key="`${change.what}-${change.name}`"
            >
              <strong>{{ change.what === 'cash' ? t('change.cash') : change.name }}</strong>
              {{ t('change.from_to', { before: change.before, after: change.after }) }}
            </li>
          </ul>
          <p
            v-for="note in thing.notes"
            :key="note"
            class="note muted"
          >
            {{ note }}
          </p>
          <p
            v-for="problem in thing.problems"
            :key="problem"
            class="problem"
          >
            {{ problem }}
          </p>
          <fieldset
            v-for="question in thing.questions"
            :key="question.key"
            class="question"
          >
            <legend>{{ question.text }}</legend>
            <label
              v-for="option in question.options"
              :key="option.value"
              class="option"
            >
              <input
                type="radio"
                :name="`${at}-${question.key}`"
                :value="option.value"
                :checked="answers[at]?.[question.key] === option.value"
                :disabled="looking"
                @change="answer(at, question.key, option.value)"
              >
              {{ option.label }}
            </label>
          </fieldset>
        </li>
      </ul>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="button"
          label="Save"
          :disabled="!ready || looking"
          :loading="state === 'saving'"
          @click="save"
        />
        <Button
          type="button"
          label="Not right"
          severity="secondary"
          text
          :disabled="state === 'saving'"
          @click="emit('discard')"
        />
      </div>
    </template>

    <template v-else>
      <ul class="things">
        <li
          v-for="item in saved"
          :key="item.id"
          class="thing"
        >
          <p
            class="sentence"
            :class="{ undone: item.undone }"
          >
            {{ item.card }}
          </p>
          <p
            v-if="item.undone"
            class="muted"
            role="status"
          >
            Taken back: {{ item.undone_because }}
          </p>
          <p
            v-else-if="undoing !== item.id"
            class="muted"
            role="status"
          >
            Saved.
            <button
              type="button"
              class="link-button"
              @click="askWhy(item)"
            >
              Undo
            </button>
          </p>
          <form
            v-else
            class="why"
            @submit.prevent="undo(item)"
          >
            <label :for="`why-${item.id}`">Why do you take it back?</label>
            <input
              :id="`why-${item.id}`"
              v-model="because"
              maxlength="200"
              autocomplete="off"
            >
            <Button
              type="submit"
              label="Take it back"
              size="small"
              :loading="undoBusy"
              :disabled="!because.trim()"
            />
            <Button
              type="button"
              label="Keep it"
              severity="secondary"
              text
              size="small"
              @click="undoing = null"
            />
          </form>
        </li>
      </ul>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
    </template>
  </section>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.things {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.changes {
  margin: 0.25rem 0;
  padding: 0;
  list-style: none;
}

.sentence {
  font-size: 1.0625rem;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.sentence.undone {
  text-decoration: line-through;
  font-weight: 400;
}

.problem {
  color: var(--p-red-600);
}

.question {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  border: 0;
  padding: 0;
}

.option {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}

.why {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 0.5rem;
}

.why input {
  flex: 1;
  min-width: 10rem;
}

.buttons {
  display: flex;
  gap: 0.5rem;
}
</style>
