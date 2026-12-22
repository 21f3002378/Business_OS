<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Textarea from 'primevue/textarea'
import Message from 'primevue/message'
import { computed, onMounted, ref } from 'vue'

import {
  correctWords,
  getPanel,
  giveRound,
  makeLink,
  openReview,
  ownerDoor,
  pasteComments,
  writeOk,
} from '@/api/review.js'
import { cutDownloadUrl } from '@/api/video.js'
import ReviewView from '@/components/clients/ReviewView.vue'

/** The owner's side of the client's review: the client view, the change list, round 2, the OK. */

const props = defineProps({
  companyId: { type: String, required: true },
  orderId: { type: String, required: true },
})

/** @type {import('vue').Ref<import('@/api/review.js').ReviewPanel | null>} */
const panel = ref(null)
const error = ref('')
const note = ref('')
const busy = ref(false)
const needsAnswer = ref(false)
const extra = ref('')
const pasted = ref('')
const typed = ref({})
const door = computed(() => ownerDoor(props.companyId, props.orderId))
const viewKey = ref(0)

async function load() {
  try {
    panel.value = await getPanel(props.companyId, props.orderId)
    error.value = ''
  } catch (e) {
    error.value = e.status === 404 ? '' : e.message
  }
}
onMounted(load)

async function act(call) {
  busy.value = true
  error.value = ''
  note.value = ''
  try {
    const answer = await call()
    if (answer?.review !== undefined) panel.value = answer
    else await load()
    viewKey.value += 1
    return answer
  } catch (e) {
    if (e.code === 'round_costs') needsAnswer.value = true
    error.value = e.message
    return null
  } finally {
    busy.value = false
  }
}

const open = () => act(() => openReview(props.companyId, props.orderId))
const round = (how = {}) =>
  act(async () => {
    const answer = await giveRound(props.companyId, props.orderId, how)
    needsAnswer.value = false
    return answer
  })
async function paste() {
  const done = await act(() => pasteComments(props.companyId, props.orderId, pasted.value))
  if (done) {
    pasted.value = ''
    note.value = 'The comments are being sorted. They come to the list in a minute.'
    // The Delivery manager sorts them one by one, so look again after a while
    setTimeout(load, 8000)
  }
}
const ok = () => act(() => writeOk(props.companyId, props.orderId))
const saveWords = (row) =>
  act(() => correctWords(props.companyId, props.orderId, row.note_id, typed.value[row.note_id] ?? ''))

async function link() {
  const made = await act(() => makeLink(props.companyId, props.orderId))
  if (made?.path) note.value = `The link for the client: ${made.path}`
}

const clock = (seconds) => {
  const whole = Math.round(seconds ?? 0)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}
const RULES = {
  must_cut: 'These words are cut next time',
  must_keep: 'These words come back next time',
  words: 'You type the right words',
  heading: 'The heading is changed',
  free: 'For a person',
}
const answered = computed(() => panel.value?.review?.state === 'answered')
const rows = computed(() => panel.value?.changes ?? [])
</script>

<template>
  <section
    class="owner-review"
    aria-label="The client view of this video"
  >
    <Message
      v-if="error"
      severity="warn"
    >
      {{ error }}
    </Message>
    <Message
      v-if="note"
      severity="info"
    >
      {{ note }}
    </Message>

    <template v-if="panel">
      <template v-if="!panel.review">
        <p>Open the client view when the cut is made and checked.</p>
        <Button
          label="Open the client view"
          :disabled="busy"
          @click="open"
        />
      </template>

      <template v-else>
        <p class="muted">
          Round {{ panel.review.round }}. This is what the client sees.
        </p>
        <ReviewView
          :key="viewKey"
          :door="door"
          @changed="load"
        />

        <template v-if="rows.length">
          <h3>The change list</h3>
          <ul class="changes">
            <li
              v-for="row in rows"
              :key="row.note_id"
            >
              <strong>{{ row.section_title }}</strong>
              <span v-if="row.at_second != null">&nbsp;{{ clock(row.at_second) }}&nbsp;</span>
              {{ row.kind === 'heading' ? `New heading: ${row.heading_new}` : row.text }}
              <span class="muted">
                {{ RULES[row.rule] }}
                <template v-if="row.source === 'pasted'">(pasted)</template>
              </span>
              <template v-if="row.rule === 'words'">
                <p
                  v-if="row.caption"
                  class="muted"
                >
                  The caption now says: {{ row.caption }}
                </p>
                <InputText
                  v-model="typed[row.note_id]"
                  :aria-label="`The right words for ${row.section_title}`"
                />
                <Button
                  label="Save the words"
                  size="small"
                  severity="secondary"
                  :disabled="busy"
                  @click="saveWords(row)"
                />
              </template>
            </li>
          </ul>
          <div
            v-if="answered"
            class="actions"
          >
            <Button
              label="Give round 2"
              :disabled="busy || needsAnswer"
              @click="round()"
            />
          </div>
          <div
            v-if="needsAnswer"
            class="card"
          >
            <p>This is more rounds than the quote has. Is it free, or paid for?</p>
            <Button
              label="Free"
              severity="secondary"
              @click="round({ free: true })"
            />
            <label for="extra">Or an amount for the last bill</label>
            <InputText
              id="extra"
              v-model="extra"
              inputmode="numeric"
            />
            <Button
              label="Charge it"
              :disabled="!Number(extra)"
              @click="round({ extra_minor: Math.round(Number(extra) * 100) })"
            />
          </div>
        </template>

        <div
          v-if="panel.may_write_ok"
          class="card"
        >
          <p>The client approved all.</p>
          <Button
            label="Write down the client's OK"
            :disabled="busy"
            @click="ok"
          />
        </div>
        <p v-else-if="panel.ok_written">
          The client's OK is written down. The final file is being made.
        </p>

        <div class="card">
          <label for="pasted">Paste what the client wrote on WhatsApp</label>
          <Textarea
            id="pasted"
            v-model="pasted"
            rows="4"
            auto-resize
          />
          <Button
            label="Sort these comments"
            severity="secondary"
            :disabled="busy || !pasted.trim()"
            @click="paste"
          />
        </div>
        <a
          :href="cutDownloadUrl(companyId, orderId, 'notes')"
          download
        >Delivery notes</a>
        <Button
          label="Link for the client"
          severity="secondary"
          size="small"
          :disabled="busy"
          @click="link"
        />
      </template>
    </template>
  </section>
</template>

<style scoped>
.owner-review {
  display: grid;
  gap: 0.75rem;
}

.changes {
  display: grid;
  gap: 0.75rem;
  padding-left: 1.25rem;
}

.card {
  display: grid;
  gap: 0.5rem;
  padding: 1rem;
  border: 1px solid var(--p-surface-200, #ddd);
  border-radius: 12px;
}

.actions {
  display: flex;
  gap: 0.5rem;
}
</style>
