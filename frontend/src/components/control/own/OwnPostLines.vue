<script setup>
import { computed } from 'vue'

import LineList from './LineList.vue'

/**
 * **What it knows** (S47-09): up to 10 short lines of the owner's ("We ship in 3 to 5 days.").
 * The post reads only these and the message it is given. No password or secret number: the
 * server refuses such a line with a sentence.
 *
 * Props: `form` (bounds, `reads_only`). v-model: the draft (`lines`).
 */

const draft = defineModel({ type: Object, required: true })
const props = defineProps({
  form: { type: Object, required: true },
})

const bounds = computed(() => props.form.bounds ?? {})
</script>

<template>
  <div class="part-body">
    <p class="reads-only">
      {{ form.reads_only }}
    </p>
    <LineList
      v-model="draft.lines"
      label="Line"
      :most="bounds.lines ?? 10"
      :longest="bounds.line ?? 200"
      placeholder="For example: We ship in 3 to 5 days."
    />
    <p class="field-help">
      Short facts it may use. Never a password or a bank number.
    </p>
  </div>
</template>

<style scoped>
.part-body {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.reads-only {
  font-weight: 500;
}
</style>
