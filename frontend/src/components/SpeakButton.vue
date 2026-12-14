<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue'

import { agreed, joined, language, LANGUAGES, listener, problemOf, recognizer } from '@/lib/speech.js'

/**
 * Speak instead of typing. The words land in the text box, where the owner can correct them;
 * nothing is ever sent from here.
 */

const props = defineProps({
  /** Only for sample companies: the sound leaves the computer. */
  isSample: { type: Boolean, required: true },
  /** The text is on its way to the server. */
  disabled: { type: Boolean, default: false },
  longest: { type: Number, default: 4000 },
})

/** What is in the text box. */
const text = defineModel({ type: String, required: true })

const Recognizer = recognizer()
/** @type {import('vue').Ref<any>} */
const running = shallowRef(null)
/** What is not certain yet. */
const hearing = ref('')
const error = ref('')
const asking = ref(false)
const listening = computed(() => running.value !== null)

function press() {
  error.value = ''
  if (listening.value) running.value.stop()
  else if (agreed.value) listen()
  else asking.value = true
}

function agree() {
  agreed.value = true
  asking.value = false
  listen()
}

function listen() {
  const mine = new Recognizer()
  mine.lang = language.value
  mine.continuous = true
  mine.interimResults = true
  mine.onresult = (event) => {
    if (running.value !== mine) return
    let open = ''
    for (let at = event.resultIndex; at < event.results.length; at += 1) {
      const said = event.results[at]
      if (said.isFinal) text.value = joined(text.value, said[0].transcript, props.longest)
      else open += said[0].transcript
    }
    hearing.value = open
  }
  mine.onerror = (event) => {
    if (running.value === mine && event.error !== 'aborted') error.value = problemOf(event.error)
  }
  mine.onend = () => {
    if (running.value === mine) end()
  }
  running.value = mine
  try {
    mine.start()
  } catch {
    end()
    error.value = problemOf('')
  }
}

function end() {
  running.value = null
  hearing.value = ''
}

/** Nothing that is heard from now on counts. */
function drop() {
  const old = running.value
  end()
  old?.abort()
}

watch(
  () => props.disabled || !props.isSample,
  (off) => off && drop(),
)
onBeforeUnmount(drop)
</script>

<template>
  <div
    v-if="isSample"
    class="speak"
  >
    <small
      v-if="!Recognizer"
      class="muted"
    >
      This browser cannot listen. In Microsoft Edge or Chrome you can speak instead of typing.
    </small>
    <template v-else>
      <div class="row">
        <Button
          type="button"
          :label="listening ? 'Stop' : 'Speak'"
          :severity="listening ? 'danger' : 'secondary'"
          :aria-pressed="listening"
          outlined
          size="small"
          :disabled="disabled"
          @click="press"
        />
        <Select
          v-model="language"
          :options="LANGUAGES"
          option-label="label"
          option-value="value"
          aria-label="The language you speak"
          size="small"
          :disabled="listening"
        />
        <small
          role="status"
          class="muted"
        >
          {{ listening ? hearing || 'Listening. Press Stop when you are done.' : '' }}
        </small>
      </div>
      <Message
        v-if="asking"
        severity="info"
      >
        <p>
          To turn your words into text, the browser sends the sound to {{ listener() }}. BusinessOS keeps
          only the text. Please do not say names or phone numbers of real customers.
        </p>
        <div class="row">
          <Button
            type="button"
            label="OK, listen"
            size="small"
            @click="agree"
          />
          <Button
            type="button"
            label="No, I will type"
            severity="secondary"
            text
            size="small"
            @click="asking = false"
          />
        </div>
      </Message>
      <Message
        v-if="error"
        severity="warn"
      >
        {{ error }}
      </Message>
    </template>
  </div>
</template>

<style scoped>
.speak {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
