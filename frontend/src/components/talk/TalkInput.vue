<script setup>
import Button from 'primevue/button'
import Textarea from 'primevue/textarea'
import { useId } from 'vue'

import SpeakButton from '@/components/common/SpeakButton.vue'

/** One line that grows. Enter sends, Shift and Enter make a new line. */

const props = defineProps({
  isSample: { type: Boolean, required: true },
  /** Asking is not possible now. */
  disabled: { type: Boolean, default: false },
  /** The last question is still being answered. */
  busy: { type: Boolean, default: false },
  placeholder: { type: String, default: 'Ask about your company' },
})

const emit = defineEmits(['send'])
const text = defineModel({ type: String, required: true })
const id = useId()

function send() {
  if (!props.disabled && !props.busy && text.value.trim()) emit('send', text.value.trim())
}

/** @param {KeyboardEvent} event */
function onEnter(event) {
  // While a Hindi word is being composed, Enter belongs to the keyboard
  if (event.shiftKey || event.isComposing) return
  event.preventDefault()
  send()
}
</script>

<template>
  <form
    class="talk-input"
    @submit.prevent="send"
  >
    <label
      :for="id"
      class="hidden-label"
    >Your question</label>
    <div class="row">
      <Textarea
        :id="id"
        v-model="text"
        auto-resize
        rows="1"
        maxlength="1000"
        :placeholder="placeholder"
        :disabled="disabled"
        @keydown.enter="onEnter"
      />
      <Button
        type="submit"
        label="Send"
        :disabled="disabled || busy || !text.trim()"
      />
    </div>
    <SpeakButton
      v-model="text"
      :is-sample="isSample"
      :disabled="disabled"
      :longest="1000"
    />
  </form>
</template>

<style scoped>
.talk-input {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.row {
  display: flex;
  align-items: flex-end;
  gap: 0.5rem;
}

.row textarea {
  flex: 1;
  max-height: 8rem;
}

.hidden-label {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
</style>
