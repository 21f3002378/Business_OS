<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import MultiSelect from 'primevue/multiselect'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { computed, useId, watch } from 'vue'

import {
  ANSWER,
  CHECK,
  FILL,
  MOST_EXAMPLES,
  NEEDED,
  SORT,
  exampleReady,
  newExample,
  newUid,
  rightOf,
} from '@/stores/ownPosts.js'

import WordChips from './WordChips.vue'

/**
 * **Your examples** (S47-09, D306): five cards (up to ten), each a message and the right answer
 * of every kind of work, in that work's own shape: the sort (only one of the post's sorts), words
 * the reply must say and must never say, the fields of a form, the points of a checklist. The
 * test needs five ready examples. They are the company's data: they stay in the database.
 *
 * Props: `form` (the server's form: forms, checklists, bounds). v-model: the draft (`works`,
 * `examples`).
 */

const draft = defineModel({ type: Object, required: true })
const props = defineProps({
  form: { type: Object, required: true },
})

const id = useId()
const bounds = computed(() => props.form.bounds ?? {})
const most = computed(() => bounds.value.examples ?? MOST_EXAMPLES)
const needed = computed(() => bounds.value.examples_needed ?? NEEDED)

// Every example has a right answer for every work, also for a work ticked later
watch(
  () => [draft.value.works.map((work) => work.uid).join(), draft.value.examples.length],
  () => {
    for (const example of draft.value.examples) {
      for (const work of draft.value.works) rightOf(example, work)
    }
  },
  { immediate: true },
)

const ready = computed(
  () => draft.value.examples.filter((example) => exampleReady(example, draft.value.works)).length,
)

const sortOptions = (work) =>
  work.settings.sorts.map((sort, index) => ({
    uid: sort.uid,
    label: sort.label.trim() || `Sort ${index + 1}`,
  }))

const fieldsOf = (work) =>
  props.form.forms.find((each) => each.key === work.settings.form)?.fields ?? []

const pointsOf = (work) =>
  props.form.checklists.find((each) => each.key === work.settings.checklist)?.points ?? []

const STATES = [
  { key: '', label: 'Not said' },
  { key: 'done', label: 'Done' },
  { key: 'not_done', label: 'Not done' },
  { key: 'cannot_tell', label: 'Cannot tell' },
]

function addValue(right) {
  if (right.values.length >= (bounds.value.values ?? 3)) return
  right.values.push({ uid: newUid(), field: '', value: '' })
}

const dropValue = (right, uid) => (right.values = right.values.filter((each) => each.uid !== uid))

function addExample() {
  if (draft.value.examples.length >= most.value) return
  draft.value.examples.push(newExample())
}

function dropExample(uid) {
  if (draft.value.examples.length <= needed.value) return
  draft.value.examples = draft.value.examples.filter((example) => example.uid !== uid)
}
</script>

<template>
  <div class="part-body">
    <p class="field-help">
      Write messages like the ones you get, and the right answer for each. Made-up names are best.
    </p>
    <p
      class="count"
      role="status"
      data-ready
    >
      {{ `${ready} of ${needed} examples ready` }}
    </p>
    <p
      v-if="!draft.works.length"
      class="muted"
    >
      Choose what it does first: each example needs the right answer of each kind of work.
    </p>

    <ol class="examples">
      <li
        v-for="(example, number) in draft.examples"
        :key="example.uid"
        class="example"
        :data-example="number + 1"
      >
        <div class="top">
          <h3>Example {{ number + 1 }}</h3>
          <Tag
            :value="exampleReady(example, draft.works) ? 'Ready' : 'Not ready'"
            :severity="exampleReady(example, draft.works) ? 'success' : 'secondary'"
          />
        </div>
        <div class="field">
          <label :for="`${id}-text-${example.uid}`">The message</label>
          <Textarea
            :id="`${id}-text-${example.uid}`"
            v-model="example.text"
            :maxlength="bounds.message ?? 4000"
            rows="2"
            auto-resize
            placeholder="For example: Do you ship to Pune? How many days?"
          />
        </div>

        <div
          v-for="work in draft.works"
          :key="work.uid"
          class="right"
          :data-right="work.ability"
        >
          <p class="right-title">
            {{ work.title || work.ability }}: the right answer
          </p>

          <div
            v-if="work.ability === SORT"
            class="field"
          >
            <Select
              v-model="rightOf(example, work).sort"
              :options="sortOptions(work)"
              option-label="label"
              option-value="uid"
              placeholder="Choose the right sort"
              :aria-label="`The right sort of example ${number + 1}`"
              class="wide"
            />
          </div>

          <div
            v-else-if="work.ability === FILL"
            class="field"
          >
            <ul class="values">
              <li
                v-for="value in rightOf(example, work).values"
                :key="value.uid"
              >
                <Select
                  v-model="value.field"
                  :options="fieldsOf(work)"
                  option-label="label"
                  option-value="key"
                  placeholder="Field"
                  aria-label="Field"
                />
                <InputText
                  v-model="value.value"
                  :maxlength="bounds.value ?? 200"
                  aria-label="Its right value"
                  placeholder="Its right value"
                />
                <Button
                  label="Take away"
                  text
                  size="small"
                  severity="secondary"
                  @click="dropValue(rightOf(example, work), value.uid)"
                />
              </li>
            </ul>
            <Button
              v-if="rightOf(example, work).values.length < (bounds.values ?? 3)"
              label="Add a field"
              text
              size="small"
              class="start"
              @click="addValue(rightOf(example, work))"
            />
            <label
              :for="`${id}-missing-${example.uid}-${work.uid}`"
              class="small-label"
            >Still missing</label>
            <MultiSelect
              v-model="rightOf(example, work).missing"
              :input-id="`${id}-missing-${example.uid}-${work.uid}`"
              :options="fieldsOf(work)"
              option-label="label"
              option-value="key"
              placeholder="Fields the message does not give"
              display="chip"
              class="wide"
            />
          </div>

          <div
            v-else-if="work.ability === CHECK"
            class="field"
          >
            <p
              v-if="!pointsOf(work).length"
              class="muted small"
            >
              Choose its checklist first.
            </p>
            <ul class="points">
              <li
                v-for="point in pointsOf(work)"
                :key="point.key"
              >
                <span>{{ point.text }}</span>
                <Select
                  v-model="rightOf(example, work).points[point.key]"
                  :options="STATES"
                  option-label="label"
                  option-value="key"
                  :aria-label="`${point.text}: the right state`"
                />
              </li>
            </ul>
          </div>

          <div
            v-else
            class="words"
          >
            <WordChips
              v-model="rightOf(example, work).must_say"
              :label="work.ability === ANSWER ? 'Words the answer must say' : 'Words the reply must say'"
              :most="bounds.words ?? 3"
              :longest="bounds.word ?? 40"
            />
            <WordChips
              v-model="rightOf(example, work).never_say"
              label="Words it must never say"
              :most="bounds.words ?? 3"
              :longest="bounds.word ?? 40"
              placeholder="For example: free"
            />
            <span
              v-if="work.ability === ANSWER"
              class="check-field"
            >
              <Checkbox
                v-model="rightOf(example, work).not_known"
                :input-id="`${id}-unknown-${example.uid}`"
                binary
              />
              <label :for="`${id}-unknown-${example.uid}`">Its lines do not say: it should say it does not know</label>
            </span>
          </div>
        </div>

        <Button
          v-if="draft.examples.length > needed"
          label="Take this example away"
          text
          size="small"
          severity="secondary"
          class="start"
          @click="dropExample(example.uid)"
        />
      </li>
    </ol>
    <Button
      v-if="draft.examples.length < most"
      label="Add an example"
      text
      size="small"
      class="start"
      @click="addExample"
    />
  </div>
</template>

<style scoped>
.part-body {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.count {
  font-size: 1.25rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.examples {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.example {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 0.875rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
  min-width: 0;
}

.top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.top h3 {
  margin: 0;
}

.right {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.625rem;
  border-radius: 8px;
  background: var(--p-surface-50);
  min-width: 0;
}

.right-title {
  font-size: 0.875rem;
  font-weight: 600;
}

.words {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(13rem, 100%), 1fr));
  gap: 0.75rem;
}

.values,
.points {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.values li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.5fr) auto;
  gap: 0.375rem;
  align-items: center;
}

.points li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.375rem;
}

.points li > span {
  flex: 1 1 12rem;
  min-width: 0;
}

@media (max-width: 560px) {
  .values li {
    grid-template-columns: minmax(0, 1fr);
  }
}

.small-label {
  font-size: 0.875rem;
  color: var(--p-text-muted-color);
}

.wide {
  width: 100%;
}

.start {
  align-self: flex-start;
}

.small {
  font-size: 0.875rem;
}
</style>
