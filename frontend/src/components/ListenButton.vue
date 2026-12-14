<script setup>
import Button from 'primevue/button'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import { LANGUAGES, voiceFor } from '@/lib/speech.js'

/** Reads sentences aloud, in Hindi or English. */

const props = defineProps({
  /** The sentences in this language. @type {import('vue').PropType<(lang: string) => { lang: string, text: string }[]>} */
  sentences: { type: Function, required: true },
  isSample: { type: Boolean, required: true },
})

const speech = window.speechSynthesis
/** The browser knows its voices only after a moment. */
const ready = ref(0)
const look = () => (ready.value += 1)
onMounted(() => speech?.addEventListener('voiceschanged', look))

const choices = computed(() =>
  ready.value < 0 ? [] : LANGUAGES.filter(({ value }) => voiceFor(value, props.isSample)),
)
/** The language that is being read. @type {import('vue').Ref<string | null>} */
const reading = ref(null)
/** Every start has its own number, so an old one cannot end a new one. */
let turn = 0

/** @param {string} lang */
function read(lang) {
  stop()
  const mine = turn
  const all = props.sentences(lang).map(({ lang: own, text }) => {
    const part = new SpeechSynthesisUtterance(text)
    const voice = voiceFor(own, props.isSample) ?? voiceFor(lang, props.isSample)
    part.voice = voice
    part.lang = voice.lang
    part.onerror = () => mine === turn && (reading.value = null)
    return part
  })
  all.at(-1).onend = () => mine === turn && (reading.value = null)
  reading.value = lang
  all.forEach((part) => speech.speak(part))
}

function stop() {
  turn += 1
  if (reading.value) speech.cancel()
  reading.value = null
}

onBeforeUnmount(() => {
  speech?.removeEventListener('voiceschanged', look)
  stop()
})
</script>

<template>
  <div
    v-if="choices.length"
    class="listen"
  >
    <Button
      v-if="reading"
      type="button"
      label="Stop reading"
      severity="danger"
      outlined
      size="small"
      @click="stop"
    />
    <template v-else>
      <Button
        v-for="{ value, label } in choices"
        :key="value"
        type="button"
        :label="`Listen in ${label}`"
        severity="secondary"
        outlined
        size="small"
        @click="read(value)"
      />
    </template>
  </div>
</template>

<style scoped>
.listen {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
