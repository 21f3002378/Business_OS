<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, reactive, ref, useId, watch } from 'vue'

/**
 * The company's own text plan (S47-03, S47-10): what it writes, how long, how many sentences,
 * and words it never says. Code's checks stay: no number that is in no fact, no promise words.
 * Emits `save` with the values; the panel sends them.
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/definitions.js').OneList>} */
  list: { type: Object, required: true },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['save'])

const id = useId()
const form = reactive({ about: '', longest: null, fewest: null, most: null, never: [] })
const newWord = ref('')
const wordProblem = ref('')

function fill() {
  const body = props.list.body
  form.about = body.about ?? ''
  form.longest = body.longest ?? null
  form.fewest = body.fewest_sentences ?? null
  form.most = body.most_sentences ?? null
  form.never = [...(body.never_say ?? [])]
}
watch(() => props.list, fill, { immediate: true })

const bounds = computed(() => props.list.bounds)
const fields = computed(() => props.list.fields)
const longest = computed(() => bounds.value.longest ?? [10, 600])
const sentences = computed(() => bounds.value.sentences ?? [1, 30])
const mostWords = computed(() => bounds.value.never_say ?? 10)

function addWord() {
  wordProblem.value = ''
  const word = newWord.value.trim().replace(/\s+/g, ' ')
  if (!word) return
  if (form.never.some((each) => each.toLowerCase() === word.toLowerCase())) {
    wordProblem.value = 'This word is in the list already.'
    return
  }
  if (form.never.length >= mostWords.value) {
    wordProblem.value = `At most ${mostWords.value} words.`
    return
  }
  form.never.push(word)
  newWord.value = ''
}

const dropWord = (word) => (form.never = form.never.filter((each) => each !== word))

const orderProblem = computed(() =>
  form.fewest !== null && form.most !== null && form.fewest > form.most
    ? 'The fewest sentences cannot be more than the most.'
    : '',
)

function save() {
  if (orderProblem.value) return
  /** @type {Record<string, any>} */
  const values = { about: form.about.trim(), never_say: [...form.never] }
  if (form.longest !== null) values.longest = form.longest
  if (form.fewest !== null) values.fewest_sentences = form.fewest
  if (form.most !== null) values.most_sentences = form.most
  emit('save', values)
}
</script>

<template>
  <form
    class="list-editor"
    @submit.prevent="save"
  >
    <label class="field">
      <span>{{ fields.about ?? 'What it writes' }}</span>
      <Textarea
        v-model="form.about"
        :maxlength="bounds.about"
        rows="3"
        auto-resize
        fluid
      />
    </label>

    <div class="numbers">
      <label class="field">
        <span>{{ fields.longest ?? 'Longest, in words' }}</span>
        <InputNumber
          v-model="form.longest"
          :min="longest[0]"
          :max="longest[1]"
          input-class="number"
        />
      </label>
      <label class="field">
        <span>{{ fields.fewest_sentences ?? 'Fewest sentences' }}</span>
        <InputNumber
          v-model="form.fewest"
          :min="sentences[0]"
          :max="sentences[1]"
          input-class="number"
        />
      </label>
      <label class="field">
        <span>{{ fields.most_sentences ?? 'Most sentences' }}</span>
        <InputNumber
          v-model="form.most"
          :min="sentences[0]"
          :max="sentences[1]"
          input-class="number"
        />
      </label>
    </div>
    <small
      v-if="orderProblem"
      class="error"
      role="alert"
    >{{ orderProblem }}</small>

    <div class="field">
      <span :id="`${id}-never`">{{ fields.never_say ?? 'Words it never says' }}</span>
      <ul
        v-if="form.never.length"
        class="chips"
        data-own-words
      >
        <li
          v-for="word in form.never"
          :key="word"
        >
          <span>{{ word }}</span>
          <button
            type="button"
            class="x"
            :aria-label="`Take away ${word}`"
            @click="dropWord(word)"
          >
            ×
          </button>
        </li>
      </ul>
      <div
        v-if="form.never.length < mostWords"
        class="add-word"
      >
        <InputText
          v-model="newWord"
          :maxlength="bounds.never_word"
          aria-label="A word it never says"
          @keydown.enter.prevent="addWord"
        />
        <Button
          label="Add"
          severity="secondary"
          outlined
          size="small"
          @click="addWord"
        />
      </div>
      <Message
        v-if="wordProblem"
        severity="warn"
        size="small"
      >
        {{ wordProblem }}
      </Message>
    </div>

    <p class="muted small">
      The app still checks every text: no number that is not in the facts, and no promise.
    </p>

    <div class="buttons">
      <Button
        type="submit"
        label="Save"
        :loading="saving"
        :disabled="!form.about.trim() || !!orderProblem || saving"
      />
    </div>
  </form>
</template>

<style scoped>
.list-editor {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.field > span {
  font-size: 0.875rem;
  font-weight: 500;
}

.numbers {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem 1rem;
}

.numbers :deep(.number) {
  width: 6rem;
}

.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.chips li {
  display: inline-flex;
  align-items: center;
  gap: 0.125rem;
  padding: 0.2rem 0.3rem 0.2rem 0.75rem;
  border-radius: 999px;
  background: var(--p-surface-100);
  font-size: 0.875rem;
}

.x {
  padding: 0 0.4rem;
  border: 0;
  border-radius: 1rem;
  background: none;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.x:focus-visible {
  outline: 2px solid var(--p-primary-color);
}

.add-word {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.error {
  color: var(--p-red-600);
}

.small {
  font-size: 0.8125rem;
}
</style>
