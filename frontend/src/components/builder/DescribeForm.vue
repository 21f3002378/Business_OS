<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { ref, useId, watch } from 'vue'

import SpeakButton from '@/components/SpeakButton.vue'

/** The owner tells about the business, as they would tell a friend. */

const props = defineProps({
  /** The text as it was before, or as it was typed. */
  text: { type: String, default: '' },
  /** Sample or real is decided once, at the start. */
  askForSample: { type: Boolean, default: true },
  /** What was decided, when it is not asked here. */
  sample: { type: Boolean, default: true },
  sending: { type: Boolean, default: false },
  error: { type: String, default: '' },
})

const emit = defineEmits(['send', 'typed'])

const textId = useId()
const sampleId = useId()
const written = ref(props.text)
const isSample = ref(props.sample)
watch(written, (now) => emit('typed', now))
const tooShort = ref(false)

const SHORTEST = 20

/** @param {boolean} byHand */
function send(byHand) {
  // A double click arrives before the button is drawn as busy
  if (props.sending) return
  // Ticking boxes needs no text; only reading the text does
  tooShort.value = !byHand && written.value.trim().length < SHORTEST
  if (tooShort.value) return
  emit('send', { text: written.value.trim(), isSample: isSample.value, byHand })
}
</script>

<template>
  <form
    class="form"
    novalidate
    @submit.prevent="send(askForSample && !isSample)"
  >
    <div class="field">
      <label :for="textId">What does your business do?</label>
      <Textarea
        :id="textId"
        v-model="written"
        rows="6"
        maxlength="3000"
        auto-resize
        fluid
        :invalid="tooShort"
      />
      <SpeakButton
        v-model="written"
        :is-sample="isSample"
        :disabled="sending"
        :longest="3000"
      />
      <small class="field-help">
        Write a few sentences, as you would tell a friend: what you make, sell or do, who works
        there, and what takes most of your time. For example: “We make pickles at home and sell
        them in two shops. My sister packs them. I never know when the jars run out.”
      </small>
      <Message
        v-if="tooShort"
        severity="error"
        size="small"
        variant="simple"
      >
        Please write two or three sentences about your business.
      </Message>
    </div>

    <div
      v-if="askForSample"
      class="check-field"
    >
      <Checkbox
        v-model="isSample"
        :input-id="sampleId"
        binary
      />
      <label :for="sampleId">
        Sample company, to try it out
        <span class="field-help">
          {{
            isSample
              ? 'It can be filled with made-up records.'
              : 'For your real company no AI reads what you write. You tick a few boxes instead.'
          }}
        </span>
      </label>
    </div>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <div class="buttons">
      <Button
        type="submit"
        label="Show me my company"
        :loading="sending"
      />
      <Button
        v-if="askForSample && isSample"
        type="button"
        label="I would rather tick boxes"
        severity="secondary"
        text
        :disabled="sending"
        @click="send(true)"
      />
      <slot />
    </div>
  </form>
</template>
