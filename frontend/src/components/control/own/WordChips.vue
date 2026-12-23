<script setup>
import InputText from 'primevue/inputtext'
import { ref, useId } from 'vue'

/**
 * A few short words as chips (S47-09): "must say" and "never says" of an example. Enter or a
 * comma adds the word; the × of a chip takes it away. At most `most` words of `longest` letters.
 *
 * Props: `modelValue` (String[]), `label` (String), `most` (Number, default 3), `longest`
 * (Number, default 40), `placeholder` (String).
 */

const props = defineProps({
  modelValue: { type: Array, required: true },
  label: { type: String, required: true },
  most: { type: Number, default: 3 },
  longest: { type: Number, default: 40 },
  placeholder: { type: String, default: 'Type a word, then Enter' },
})
const emit = defineEmits(['update:modelValue'])

const id = useId()
const word = ref('')
const problem = ref('')

function add() {
  problem.value = ''
  const given = word.value.trim().replace(/,+$/, '').trim()
  if (!given) return
  if (props.modelValue.some((each) => each.toLowerCase() === given.toLowerCase())) {
    problem.value = 'This word is there already.'
    return
  }
  if (props.modelValue.length >= props.most) {
    problem.value = `At most ${props.most} words.`
    return
  }
  emit('update:modelValue', [...props.modelValue, given])
  word.value = ''
}

function drop(given) {
  problem.value = ''
  emit(
    'update:modelValue',
    props.modelValue.filter((each) => each !== given),
  )
}

function typed(event) {
  if (event.key === 'Enter' || event.key === ',') {
    event.preventDefault()
    add()
  }
}
</script>

<template>
  <div class="chips-field">
    <label
      :for="id"
      class="small-label"
    >{{ label }}</label>
    <ul
      v-if="modelValue.length"
      class="chips"
      data-own-words
    >
      <li
        v-for="each in modelValue"
        :key="each"
      >
        <span>{{ each }}</span>
        <button
          type="button"
          :aria-label="`Take away ${each}`"
          @click="drop(each)"
        >
          ×
        </button>
      </li>
    </ul>
    <InputText
      v-if="modelValue.length < most"
      :id="id"
      v-model="word"
      :maxlength="longest"
      :placeholder="placeholder"
      size="small"
      @keydown="typed"
      @blur="add"
    />
    <small
      v-if="problem"
      class="problem"
      role="status"
    >{{ problem }}</small>
  </div>
</template>

<style scoped>
.chips-field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  min-width: 0;
}

.small-label {
  font-size: 0.875rem;
  color: var(--p-text-muted-color);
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
  gap: 0.25rem;
  max-width: 100%;
  padding: 0.125rem 0.25rem 0.125rem 0.625rem;
  border-radius: 999px;
  background: var(--p-surface-100);
  font-size: 0.875rem;
  overflow-wrap: anywhere;
}

.chips button {
  width: 1.5rem;
  height: 1.5rem;
  border: 0;
  border-radius: 999px;
  background: none;
  font: inherit;
  cursor: pointer;
}

.chips button:hover,
.chips button:focus-visible {
  background: var(--p-surface-200);
}

.problem {
  color: var(--p-red-600);
}
</style>
