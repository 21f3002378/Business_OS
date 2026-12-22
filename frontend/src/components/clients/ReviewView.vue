<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { computed, onMounted, ref } from 'vue'

/**
 * What the client sees: the video, its sections, and for each "Looks good" or "Change something".
 * One component for the owner's "Client view" and for the public page (D191). What is written
 * here is only data: nothing is done by it before the owner presses (D81).
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/review.js').Door>} */
  door: { type: Object, required: true },
})
const emit = defineEmits(['changed'])

/** @type {import('vue').Ref<import('@/api/review.js').Review | null>} */
const review = ref(null)
const error = ref('')
const busy = ref(false)
const player = ref(null)
/** The section whose "Change something" is open */
const opened = ref(null)
const kind = ref('cut_this')
const text = ref('')
const heading = ref('')
const second = ref(null)

const KINDS = [
  { key: 'cut_this', label: 'Cut this' },
  { key: 'keep_more', label: 'Keep more' },
  { key: 'words_wrong', label: 'Wrong word' },
  { key: 'sound', label: 'Sound' },
  { key: 'picture', label: 'Picture' },
  { key: 'other', label: 'Something else' },
]

async function load() {
  try {
    review.value = props.door.review(await props.door.get())
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}
onMounted(load)

async function act(call) {
  busy.value = true
  error.value = ''
  try {
    review.value = props.door.review(await call())
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const clock = (seconds) => {
  const whole = Math.round(seconds ?? 0)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

const closed = computed(() => review.value?.state === 'approved')
const sentIn = computed(() => review.value?.state === 'answered')
const hasNotes = computed(() => (review.value?.sections ?? []).some((each) => each.notes.length))
const canApprove = computed(
  () =>
    !closed.value &&
    !hasNotes.value &&
    (review.value?.sections ?? []).every((each) => each.good),
)

function goTo(section) {
  if (player.value && section.start != null) player.value.currentTime = section.start
}

/** The next section after the one that plays now */
function next() {
  const now = player.value?.currentTime ?? 0
  const found = (review.value?.sections ?? []).find((each) => (each.start ?? 0) > now + 0.5)
  if (found) goTo(found)
}

function openChange(section) {
  opened.value = section.number
  second.value = player.value ? Math.round(player.value.currentTime * 10) / 10 : null
  kind.value = 'cut_this'
  text.value = ''
  heading.value = ''
}

/** "Comment here": the exact second of the player */
function takeSecond() {
  if (player.value) second.value = Math.round(player.value.currentTime * 10) / 10
}

async function saveChange(section) {
  const note = {
    section: section.number,
    at_second: second.value,
    kind: kind.value,
    text: text.value.trim(),
  }
  await act(() => props.door.note(note))
  if (!error.value) opened.value = null
}

async function saveHeading(section) {
  if (!heading.value.trim()) return
  await act(() =>
    props.door.note({
      section: section.number,
      at_second: null,
      kind: 'heading',
      text: '',
      heading_new: heading.value.trim(),
    }),
  )
  if (!error.value) opened.value = null
}
</script>

<template>
  <section
    class="review"
    aria-label="The video to look at"
  >
    <Message
      v-if="error"
      severity="warn"
    >
      {{ error }}
    </Message>

    <template v-if="review">
      <video
        v-if="review.video_url"
        ref="player"
        class="player"
        controls
        playsinline
        preload="metadata"
        :src="review.video_url"
      />
      <p
        v-else
        class="muted"
      >
        The video is not ready yet.
      </p>
      <Button
        label="Next section"
        severity="secondary"
        @click="next"
      />

      <ol class="sections">
        <li
          v-for="section in review.sections"
          :key="section.number"
          class="section"
        >
          <div class="head">
            <button
              type="button"
              class="link-button title"
              @click="goTo(section)"
            >
              {{ section.title }}
            </button>
            <span class="muted">{{ section.start != null ? clock(section.start) : '' }}</span>
            <Tag
              v-if="section.good"
              value="Looks good"
              severity="success"
            />
            <Tag
              v-else-if="section.notes.length"
              value="Changes"
              severity="warn"
            />
          </div>

          <ul
            v-if="section.notes.length"
            class="notes"
          >
            <li
              v-for="note in section.notes"
              :key="note.id"
            >
              <span v-if="note.at_second != null">{{ clock(note.at_second) }}</span>
              {{ note.kind === 'heading' ? `New heading: ${note.heading_new}` : note.text }}
              <span
                v-if="note.by === 'owner'"
                class="muted"
              >by owner</span>
            </li>
          </ul>

          <div
            v-if="!closed && !sentIn"
            class="actions"
          >
            <Button
              label="Looks good"
              :severity="section.good ? 'success' : 'secondary'"
              :disabled="busy"
              @click="act(() => door.good(section.number))"
            />
            <Button
              label="Change something"
              severity="secondary"
              :disabled="busy"
              @click="openChange(section)"
            />
          </div>

          <div
            v-if="opened === section.number"
            class="change"
          >
            <div class="chips">
              <button
                v-for="each in KINDS"
                :key="each.key"
                type="button"
                class="chip"
                :class="{ on: kind === each.key }"
                :aria-pressed="kind === each.key"
                @click="kind = each.key"
              >
                {{ each.label }}
              </button>
            </div>
            <Button
              :label="`Comment here ${second != null ? clock(second) : ''}`"
              severity="secondary"
              @click="takeSecond"
            />
            <label :for="`text-${section.number}`">What should change?</label>
            <Textarea
              :id="`text-${section.number}`"
              v-model="text"
              rows="2"
              auto-resize
            />
            <Button
              label="Add this change"
              :disabled="busy"
              @click="saveChange(section)"
            />
            <label :for="`heading-${section.number}`">A new heading for this section</label>
            <InputText
              :id="`heading-${section.number}`"
              v-model="heading"
            />
            <Button
              label="Use this heading"
              severity="secondary"
              :disabled="busy || !heading.trim()"
              @click="saveHeading(section)"
            />
          </div>
        </li>
      </ol>

      <p
        v-if="closed"
        class="done"
      >
        All approved. Thank you.
      </p>
      <p
        v-else-if="sentIn"
        class="done"
      >
        The changes were sent. A new cut comes next.
      </p>
      <div
        v-else
        class="end"
      >
        <Button
          label="Approve all"
          :disabled="busy || !canApprove"
          @click="act(() => door.approveAll())"
        />
        <Button
          label="Send my changes"
          severity="secondary"
          :disabled="busy || !hasNotes"
          @click="act(() => door.send())"
        />
      </div>
    </template>
  </section>
</template>

<style scoped>
.review {
  display: grid;
  gap: 1rem;
}

.player {
  width: 100%;
  /* An upright video (short clips) stays inside the screen */
  max-height: 70vh;
  border-radius: 12px;
  background: #000;
}

.sections {
  display: grid;
  gap: 1rem;
  padding: 0;
  list-style: none;
}

.section {
  display: grid;
  gap: 0.5rem;
  padding: 1rem;
  border: 1px solid var(--p-surface-200, #ddd);
  border-radius: 12px;
}

.head,
.actions,
.chips,
.end {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
  align-items: center;
}

.title {
  font-size: 1.1rem;
  font-weight: 600;
}

.change {
  display: grid;
  gap: 0.5rem;
}

.chip {
  border: 1px solid var(--p-surface-300, #ccc);
  border-radius: 999px;
  padding: 0.35rem 0.8rem;
  background: transparent;
  cursor: pointer;
}

.chip.on {
  background: var(--p-primary-color, #0a7a56);
  color: #fff;
  border-color: transparent;
}

.done {
  font-size: 1.1rem;
}
</style>
