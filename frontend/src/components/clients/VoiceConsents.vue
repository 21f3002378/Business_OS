<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, onMounted, ref } from 'vue'

import { uploadFile } from '@/api/media.js'
import {
  checkConsent,
  listConsents,
  recordedConsent,
  recordingUrl,
  startConsent,
  withdrawConsent,
} from '@/api/voiceConsents.js'
import { useSessionStore } from '@/stores/session.js'

/** Who agreed to a copy of their voice for this client's videos. The speaker reads a sentence;
 * the owner listens to the whole recording and presses. Only that press makes it valid. */

const props = defineProps({
  companyId: { type: String, required: true },
  contactId: { type: String, required: true },
})

const session = useSessionStore()
const consents = ref(/** @type {import('@/api/voiceConsents.js').VoiceConsent[]} */ ([]))
const page = ref(/** @type {Record<string, string>} */ ({}))
const error = ref('')
const busy = ref(false)

const adding = ref(false)
const speaker = ref('')
const language = ref('en')
const sentence = ref(null)
const recorder = ref(null)
const recorded = ref(/** @type {File | null} */ (null))
const heard = ref(/** @type {Record<string, boolean>} */ ({}))
const withdrawing = ref(/** @type {string | null} */ (null))
const why = ref('')

const canRecord = computed(
  () =>
    typeof window !== 'undefined' &&
    window.isSecureContext &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof MediaRecorder !== 'undefined',
)

async function load() {
  try {
    const found = await listConsents(props.companyId, props.contactId)
    consents.value = found.consents
    page.value = found.page
  } catch (problem) {
    error.value = problem.message
  }
}
onMounted(load)

async function show() {
  error.value = ''
  try {
    sentence.value = await startConsent(props.companyId, props.contactId, speaker.value, language.value)
  } catch (problem) {
    error.value = problem.message
  }
}

async function begin() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  const chunks = []
  const made = new MediaRecorder(stream)
  made.ondataavailable = (event) => chunks.push(event.data)
  made.onstop = () => {
    stream.getTracks().forEach((each) => each.stop())
    recorded.value = new File(chunks, 'consent.webm', { type: made.mimeType || 'audio/webm' })
    recorder.value = null
  }
  made.start()
  recorder.value = made
}

const stop = () => recorder.value?.stop()

function chosen(event) {
  recorded.value = event.target.files?.[0] ?? null
}

async function send() {
  if (!recorded.value) return
  busy.value = true
  error.value = ''
  try {
    const saved = await uploadFile(props.companyId, recorded.value, {
      ownerType: 'voice_consent',
      ownerId: props.contactId,
      role: 'voice',
    })
    const found = await recordedConsent(
      props.companyId,
      props.contactId,
      saved.id,
      speaker.value,
      language.value,
    )
    consents.value = found.consents
    adding.value = false
    sentence.value = null
    recorded.value = null
    speaker.value = ''
  } catch (problem) {
    error.value = problem.message
  } finally {
    busy.value = false
  }
}

async function check(row) {
  busy.value = true
  try {
    consents.value = (await checkConsent(props.companyId, props.contactId, row.id)).consents
  } catch (problem) {
    error.value = problem.message
  } finally {
    busy.value = false
  }
}

async function withdraw(row) {
  if (withdrawing.value !== row.id) {
    withdrawing.value = row.id
    return
  }
  busy.value = true
  try {
    const found = await withdrawConsent(props.companyId, props.contactId, row.id, why.value)
    consents.value = found.consents
    withdrawing.value = null
    why.value = ''
  } catch (problem) {
    error.value = problem.message
  } finally {
    busy.value = false
  }
}

const STATES = {
  recorded: 'Waiting for your check',
  valid: 'Valid',
  withdrawn: 'Withdrawn',
}
const day = (iso) => new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const share = (value) => `${Math.round(value * 100)}`
</script>

<template>
  <section
    class="consents"
    aria-label="Voice consents"
  >
    <Message
      v-if="error"
      severity="warn"
    >
      {{ error }}
    </Message>

    <ul
      v-if="consents.length"
      class="rows"
    >
      <li
        v-for="row in consents"
        :key="row.id"
      >
        <div class="head">
          <strong>{{ row.speaker_name }}</strong>
          <span class="tag">{{ STATES[row.state] }}</span>
          <span class="muted">{{ day(row.created_at) }}</span>
        </div>
        <audio
          v-if="row.has_recording && row.state !== 'withdrawn'"
          controls
          preload="none"
          :src="recordingUrl(companyId, contactId, row.id)"
          @ended="heard[row.id] = true"
        />
        <p
          v-if="row.words_heard !== null"
          class="muted"
        >
          {{ (page.words_heard ?? '').replace('{share}', share(row.words_heard)) }}
        </p>
        <p
          v-if="row.state === 'withdrawn' && row.withdrawn_why"
          class="muted"
        >
          {{ row.withdrawn_why }}
        </p>
        <div
          v-if="session.isOwner && row.state !== 'withdrawn'"
          class="actions"
        >
          <Button
            v-if="row.state === 'recorded'"
            :label="(page.heard ?? '').replace('{speaker}', row.speaker_name)"
            :disabled="busy || !heard[row.id]"
            @click="check(row)"
          />
          <p
            v-if="row.state === 'recorded' && !heard[row.id]"
            class="muted"
          >
            Listen to the whole recording first.
          </p>
          <template v-if="withdrawing === row.id">
            <input
              v-model="why"
              :placeholder="page.withdraw_why"
              maxlength="200"
            >
            <Button
              label="Withdraw now"
              severity="danger"
              :disabled="busy"
              @click="withdraw(row)"
            />
          </template>
          <Button
            v-else
            label="Withdraw"
            severity="secondary"
            :disabled="busy"
            @click="withdraw(row)"
          />
        </div>
      </li>
    </ul>
    <p
      v-else
      class="muted"
    >
      No voice consent for this client yet.
    </p>

    <Button
      v-if="!adding"
      label="Record a consent"
      severity="secondary"
      @click="adding = true"
    />
    <div
      v-else
      class="add"
    >
      <label>
        Speaker
        <input
          v-model="speaker"
          maxlength="80"
          aria-label="Speaker's name"
        >
      </label>
      <label>
        Language
        <select
          v-model="language"
          aria-label="Language"
        >
          <option value="en">English</option>
          <option value="hi">Hindi</option>
        </select>
      </label>
      <Button
        v-if="!sentence"
        label="Show the sentence"
        :disabled="!speaker.trim()"
        @click="show"
      />
      <template v-else>
        <p class="muted">
          {{ page.read_this }}
        </p>
        <blockquote class="sentence">
          {{ sentence.text }}
        </blockquote>
        <template v-if="canRecord">
          <Button
            v-if="!recorder"
            label="Start recording"
            severity="secondary"
            @click="begin"
          />
          <Button
            v-else
            label="Stop"
            @click="stop"
          />
        </template>
        <p
          v-else
          class="muted"
        >
          {{ page.no_microphone }}
        </p>
        <label>
          Or upload a recording
          <input
            type="file"
            accept="audio/*,video/*"
            @change="chosen"
          >
        </label>
        <Button
          label="Use this"
          :disabled="busy || !recorded"
          @click="send"
        />
      </template>
    </div>
  </section>
</template>

<style scoped>
.consents,
.add {
  display: grid;
  gap: 0.6rem;
}

.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.8rem;
}

.head,
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
  align-items: center;
}

.tag {
  background: #eef6f1;
  border-radius: 999px;
  padding: 0.1rem 0.6rem;
  font-size: 0.85rem;
}

.sentence {
  margin: 0;
  padding: 0.6rem 0.9rem;
  border-left: 3px solid #1a9d6c;
  font-size: 1.1rem;
}

audio {
  max-width: 100%;
}
</style>
