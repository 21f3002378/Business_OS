<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { onMounted, ref, useId, watch } from 'vue'

import { getFirstQuestion } from '@/api/builder.js'
import AiQuestion from '@/components/builder/AiQuestion.vue'
import SpeakButton from '@/components/common/SpeakButton.vue'
import { t } from '@/lib/i18n.js'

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
// The first question of a real company (S30-02): may the AI read what is written?
const terms = ref(/** @type {import('@/api/builder.js').Terms | null} */ (null))
const aiReads = ref(/** @type {boolean | null} */ (null))
const unanswered = ref(false)
onMounted(async () => {
  try {
    terms.value = (await getFirstQuestion()) ?? null
  } catch {
    terms.value = null
  }
})

const SHORTEST = 20
const EXAMPLES = ['pickle', 'software', 'tailor']

/** An example goes into the box, to be changed. Nothing is sent. */
function useExample(key) {
  written.value = t(`examples.${key}.text`)
  tooShort.value = false
}

/** @param {boolean} byHand */
function send(byHand) {
  // A double click arrives before the button is drawn as busy
  if (props.sending) return
  const asked = props.askForSample && !isSample.value && terms.value !== null
  unanswered.value = asked && aiReads.value === null
  if (unanswered.value) return
  const yes = asked && aiReads.value === true
  // Without the yes nothing is read by the AI: the owner ticks boxes
  const tick = byHand || (asked && !yes)
  // Ticking boxes needs no text; only reading the text does
  tooShort.value = !tick && written.value.trim().length < SHORTEST
  if (tooShort.value) return
  emit('send', {
    text: written.value.trim(),
    isSample: isSample.value,
    byHand: tick,
    aiReads: asked ? aiReads.value : null,
    termsVersion: asked ? terms.value.version : null,
  })
}
</script>

<template>
  <form
    class="form"
    novalidate
    @submit.prevent="send(askForSample && !isSample && terms === null)"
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
      <div
        class="examples"
        role="group"
        :aria-label="t('examples.label')"
      >
        <span class="field-help">{{ t('examples.label') }}</span>
        <Button
          v-for="key in EXAMPLES"
          :key="key"
          type="button"
          size="small"
          severity="secondary"
          outlined
          :label="t(`examples.${key}.button`)"
          :disabled="sending"
          @click="useExample(key)"
        />
      </div>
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
              : 'For your real company, the AI reads what you write only if you say yes below. Otherwise you tick a few boxes.'
          }}
        </span>
      </label>
    </div>

    <template v-if="askForSample && !isSample && terms">
      <AiQuestion
        v-model="aiReads"
        :terms="terms"
      />
      <Message
        v-if="unanswered"
        severity="error"
      >
        Please answer this question first.
      </Message>
      <p
        v-if="aiReads === false"
        class="muted"
      >
        No AI reads it. You tick boxes instead, and Aditi answers only simple questions.
      </p>
    </template>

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

<style scoped>
.examples {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.5rem;
}
</style>
