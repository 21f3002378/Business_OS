<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { nextTick, useId, useTemplateRef } from 'vue'

/**
 * A short list of the owner's own lines (S47-09): what the post knows, and its "never" lines.
 * One text box a line, a quiet × to take one away, **Add a line** up to `most`.
 *
 * Props: `modelValue` (String[]), `label` (String: the name of a line for screen readers),
 * `most` (Number), `longest` (Number, default 200), `placeholder` (String), `addLabel` (String).
 */

const props = defineProps({
  modelValue: { type: Array, required: true },
  label: { type: String, required: true },
  most: { type: Number, required: true },
  longest: { type: Number, default: 200 },
  placeholder: { type: String, default: '' },
  addLabel: { type: String, default: 'Add a line' },
})
const emit = defineEmits(['update:modelValue'])

const id = useId()
const list = useTemplateRef('list')

function change(index, text) {
  emit(
    'update:modelValue',
    props.modelValue.map((each, at) => (at === index ? text : each)),
  )
}

function drop(index) {
  emit(
    'update:modelValue',
    props.modelValue.filter((_, at) => at !== index),
  )
}

async function add() {
  if (props.modelValue.length >= props.most) return
  emit('update:modelValue', [...props.modelValue, ''])
  await nextTick()
  const inputs = list.value?.querySelectorAll('input')
  inputs?.[inputs.length - 1]?.focus()
}
</script>

<template>
  <div class="line-list">
    <ol
      v-if="modelValue.length"
      ref="list"
      class="rows"
    >
      <li
        v-for="(line, index) in modelValue"
        :key="index"
      >
        <InputText
          :id="`${id}-${index}`"
          :model-value="line"
          :maxlength="longest"
          :placeholder="placeholder"
          :aria-label="`${label} ${index + 1}`"
          @update:model-value="change(index, $event)"
        />
        <button
          type="button"
          class="drop"
          :aria-label="`Take away ${label.toLowerCase()} ${index + 1}`"
          @click="drop(index)"
        >
          ×
        </button>
      </li>
    </ol>
    <Button
      v-if="modelValue.length < most"
      :label="addLabel"
      text
      size="small"
      class="add"
      @click="add"
    />
    <small
      v-else
      class="muted"
    >At most {{ most }}.</small>
  </div>
</template>

<style scoped>
.line-list {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.rows li {
  display: flex;
  gap: 0.25rem;
  align-items: center;
}

.rows input {
  flex: 1;
  min-width: 0;
}

.drop {
  flex: none;
  width: 2.25rem;
  height: 2.25rem;
  border: 0;
  border-radius: 8px;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 1.25rem;
  cursor: pointer;
}

.drop:hover,
.drop:focus-visible {
  background: var(--p-surface-100);
}

.add {
  align-self: flex-start;
}
</style>
