<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

import {
  doubtsNoteSent,
  getDoubts,
  pasteDoubtsAnswer,
  useDoubtAnswers,
  doubtsSent,
} from '@/api/video.js'
import CopyText from '@/components/common/CopyText.vue'

/** What is doubtful about a video order: the questions for the client, the answer, the defaults. */

const props = defineProps({
  companyId: { type: String, required: true },
  orderId: { type: String, required: true },
})

/** @type {import('vue').Ref<import('@/api/video.js').DoubtsPanel | null>} */
const panel = ref(null)
const error = ref('')
const busy = ref(false)
const answerText = ref('')
/** The owner's own choice where they change what was found: {doubt id: key} */
const chosen = ref({})
let timer = null

async function load() {
  try {
    panel.value = await getDoubts(props.companyId, props.orderId)
    error.value = ''
  } catch (e) {
    error.value = e.status === 404 ? '' : e.message
  }
}

onMounted(() => {
  load()
  // The answer is read in the background: look again for a while
  timer = setInterval(() => waitingForTheReading.value && load(), 4000)
})
onBeforeUnmount(() => clearInterval(timer))

async function act(call) {
  busy.value = true
  error.value = ''
  try {
    panel.value = await call()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const doubts = computed(() => panel.value?.doubts ?? [])
const asked = computed(() => doubts.value.filter((each) => each.state === 'asked'))
const found = computed(() => doubts.value.filter((each) => each.state === 'found'))
const waitingForTheReading = computed(
  () =>
    Boolean(panel.value?.ask?.answer_text) &&
    asked.value.length > 0 &&
    asked.value.every((each) => each.proposed === null),
)
const proposals = computed(() => asked.value.filter((each) => each.proposed !== null))

const label = (doubt, key) => doubt.choices.find((each) => each.key === key)?.label ?? key

function stateWords(doubt) {
  if (doubt.state === 'found') return 'Not asked yet'
  if (doubt.state === 'asked') return 'Asked'
  return doubt.defaulted ? 'No answer: the usual choice was used' : 'Answered'
}

async function sendAnswer() {
  const text = answerText.value.trim()
  if (!text) return
  await act(() => pasteDoubtsAnswer(props.companyId, props.orderId, text))
  answerText.value = ''
}

const useThese = () => act(() => useDoubtAnswers(props.companyId, props.orderId, chosen.value))
</script>

<template>
  <section
    class="doubts"
    aria-label="Doubts about this video"
  >
    <Message
      v-if="error"
      severity="warn"
    >
      {{ error }}
    </Message>

    <p v-if="panel && !doubts.length">
      No doubts yet. They come after the files were looked at.
    </p>

    <ol
      v-if="doubts.length"
      class="list"
    >
      <li
        v-for="doubt in doubts"
        :key="doubt.id"
      >
        <p>{{ doubt.question }}</p>
        <p class="muted">
          <Tag
            :value="stateWords(doubt)"
            severity="secondary"
          />
          <span v-if="doubt.answer">
            {{ label(doubt, doubt.answer) }}
          </span>
        </p>
      </li>
    </ol>

    <template v-if="found.length && panel?.ask && !panel.ask.sent_on">
      <h3>Send this to the client</h3>
      <CopyText
        :text="panel.ask.text"
        what="the questions about the video"
        then="Send it yourself, then press I sent it."
      />
      <Button
        label="I sent it"
        :disabled="busy"
        @click="act(() => doubtsSent(companyId, orderId))"
      />
    </template>

    <template v-if="asked.length && !panel?.ask?.answer_text">
      <h3>The client's answer</h3>
      <p class="muted">
        If nobody answers in {{ panel.answer_within_hours }} hours, we use the usual choices and
        tell the client.
      </p>
      <label for="doubts-answer">Paste what the client wrote back</label>
      <Textarea
        id="doubts-answer"
        v-model="answerText"
        rows="3"
        auto-resize
      />
      <Button
        label="Read the answer"
        :disabled="busy || !answerText.trim()"
        @click="sendAnswer"
      />
    </template>

    <p v-if="waitingForTheReading">
      Reading the answer...
    </p>

    <template v-if="proposals.length">
      <h3>This is what we found in the answer</h3>
      <ul class="list">
        <li
          v-for="doubt in proposals"
          :key="doubt.id"
        >
          <span class="muted">{{ doubt.question }}</span>
          <select
            v-model="chosen[doubt.id]"
            :aria-label="doubt.question"
          >
            <option
              :value="undefined"
              disabled
              hidden
            >
              {{ label(doubt, doubt.proposed) }}
            </option>
            <option
              v-for="choice in doubt.choices"
              :key="choice.key"
              :value="choice.key"
            >
              {{ choice.label }}
            </option>
          </select>
        </li>
      </ul>
      <Button
        label="Use these answers"
        :disabled="busy"
        @click="useThese"
      />
    </template>

    <template v-if="panel?.note && !panel.note.sent_on">
      <h3>Tell the client what we used</h3>
      <CopyText
        :text="panel.note.text"
        what="the note about the usual choices"
        then="Send it yourself, then press I sent it."
      />
      <Button
        label="I sent it"
        :disabled="busy"
        @click="act(() => doubtsNoteSent(companyId, orderId))"
      />
    </template>
  </section>
</template>

<style scoped>
.doubts {
  display: grid;
  gap: 0.75rem;
}

.list {
  display: grid;
  gap: 0.75rem;
  padding-left: 1.25rem;
}

.list li {
  display: grid;
  gap: 0.25rem;
}
</style>
