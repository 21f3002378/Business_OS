<script setup>
import { computed } from 'vue'

import CopyText from '@/components/common/CopyText.vue'

/**
 * The result of an own post's work (S47-09): the sort, the text with **Copy** (the owner sends
 * it, D103), the points of a check or the fields of a form. Nothing of it was written into the
 * company's records; it stays on this card.
 *
 * Props: `result` (the task's result: `headline` and the ability's own fields).
 */

const props = defineProps({
  result: { type: Object, required: true },
})

const STATES = { done: 'Done', not_done: 'Not done', cannot_tell: 'Cannot tell' }

const sorted = computed(() => props.result.sorted_as || props.result.sort || '')
const text = computed(() => String(props.result.text ?? '').trim())
const values = computed(() => Object.entries(props.result.values ?? {}))
const items = computed(() => props.result.items ?? [])
const missing = computed(() => props.result.missing ?? [])

/** A value of a form: a word, a number, or a few of them. */
const shown = (value) =>
  Array.isArray(value) ? value.join(', ') : value && typeof value === 'object' ? JSON.stringify(value) : String(value)
</script>

<template>
  <div class="own-result">
    <p
      v-if="sorted"
      class="sorted"
    >
      <span>Sorted as:</span>
      <strong data-own-words>{{ sorted }}</strong>
      <span
        v-if="result.owner"
        class="muted"
      >It goes to you.</span>
    </p>
    <p
      v-if="result.words"
      class="muted quote"
      data-own-words
    >
      “{{ result.words }}”
    </p>
    <p
      v-if="result.then_task_id"
      class="muted"
    >
      The reply is written next, as its own piece of work.
    </p>

    <CopyText
      v-if="text"
      :text="text"
      what="the text"
    />
    <p
      v-else-if="result.not_known"
      class="muted"
    >
      Its lines do not say. You answer this one.
    </p>

    <dl
      v-if="values.length"
      class="values"
    >
      <div
        v-for="[field, value] in values"
        :key="field"
      >
        <dt>{{ field }}</dt>
        <dd data-own-words>
          {{ shown(value) }}
        </dd>
      </div>
    </dl>
    <p
      v-if="missing.length"
      class="muted"
    >
      Still missing: {{ missing.join(', ') }}
    </p>

    <ul
      v-if="items.length"
      class="items"
    >
      <li
        v-for="item in items"
        :key="item.key"
      >
        <strong>{{ STATES[item.state] ?? item.state }}</strong>
        <span data-own-words>{{ item.text ?? item.key }}</span>
        <span
          v-if="item.words"
          class="muted"
          data-own-words
        >“{{ item.words }}”</span>
      </li>
    </ul>

    <p
      v-if="!sorted && !text && !values.length && !items.length && result.headline"
      data-own-words
    >
      {{ result.headline }}
    </p>
  </div>
</template>

<style scoped>
.own-result {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.sorted {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.quote {
  overflow-wrap: anywhere;
}

.values {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  margin: 0;
}

.values dt {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.values dd {
  margin: 0;
  overflow-wrap: anywhere;
}

.items {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.items li {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}
</style>
