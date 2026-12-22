<script setup>
import Button from 'primevue/button'
import { ref, watch } from 'vue'

/** A text that the owner copies and sends, because BusinessOS sends nothing itself. */

const props = defineProps({
  text: { type: String, required: true },
  /** What it is, for example "the quote for Green Leaf Cafe" */
  what: { type: String, required: true },
  /** What to do after copying */
  then: { type: String, default: 'Now send it yourself.' },
  canCopy: { type: Boolean, default: true },
})

/** 'copied' or 'failed' */
const state = ref(null)
watch(
  () => props.text,
  () => {
    state.value = null
  },
)

async function copy() {
  state.value = null
  try {
    await navigator.clipboard.writeText(props.text)
    state.value = 'copied'
  } catch {
    state.value = 'failed'
  }
}
</script>

<template>
  <div>
    <blockquote>{{ text }}</blockquote>
    <div
      v-if="canCopy"
      class="buttons"
    >
      <Button
        :label="state === 'copied' ? 'Copied' : 'Copy'"
        :aria-label="`Copy ${what}`"
        severity="secondary"
        outlined
        size="small"
        @click="copy"
      />
      <small aria-live="polite">
        <template v-if="state === 'copied'">{{ then }}</template>
        <template v-else-if="state === 'failed'">
          Your browser did not allow this. Please select the text and copy it yourself.
        </template>
      </small>
    </div>
  </div>
</template>

<style scoped>
blockquote {
  margin: 0 0 0.5rem;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
