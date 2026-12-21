<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, ref } from 'vue'

import { addClientAnswer, changeOrderDetail, questionsSent } from '@/api/clientWork.js'
import CopyText from '@/components/common/CopyText.vue'

/** What the Receptionist read from the client's texts, and what is still open (S31-05). */

const props = defineProps({
  companyId: { type: String, required: true },
  enquiryId: { type: String, required: true },
  client: { type: String, required: true },
  order: {
    type: /** @type {import('vue').PropType<import('@/api/clientWork.js').Order>} */ (Object),
    required: true,
  },
  messages: { type: Array, default: () => [] },
})

const emit = defineEmits(['changed'])

const reading = computed(() => props.order.state === 'reading')
const waiting = computed(() => props.order.state === 'waiting_for_client')
const sendingNow = ref(null)
const error = ref('')
const pasting = ref(false)
const answer = ref('')
const editing = ref(null)
const newWords = ref('')

/**
 * @param {string} name
 * @param {() => Promise<unknown>} request
 * @param {() => void} [after]
 */
async function send(name, request, after) {
  if (sendingNow.value) return
  sendingNow.value = name
  error.value = ''
  try {
    await request()
    if (after) after()
  } catch (e) {
    error.value = e.message
  } finally {
    sendingNow.value = null
    emit('changed')
  }
}

const paste = () =>
  send(
    'answer',
    () => addClientAnswer(props.companyId, props.enquiryId, answer.value.trim()),
    () => {
      answer.value = ''
      pasting.value = false
    },
  )

function edit(detail) {
  editing.value = detail.key
  newWords.value = detail.words
}

const save = (key) =>
  send(
    `change-${key}`,
    () => changeOrderDetail(props.companyId, props.enquiryId, key, newWords.value.trim()),
    () => {
      editing.value = null
    },
  )
</script>

<template>
  <section
    class="order"
    :aria-label="`Order of ${client}`"
  >
    <p v-if="reading">
      The Receptionist is reading the text. This takes a moment.
    </p>
    <Message
      v-else-if="order.state === 'needs_owner'"
      severity="warn"
    >
      {{ order.reason ?? 'Please look at this order yourself.' }}
    </Message>

    <dl
      v-if="order.details.length"
      class="details"
    >
      <template
        v-for="detail in order.details"
        :key="detail.key"
      >
        <dt>{{ detail.label }}</dt>
        <dd>
          <template v-if="editing === detail.key">
            <input
              v-model="newWords"
              type="text"
              maxlength="500"
              :aria-label="detail.label"
            >
            <Button
              label="Save"
              size="small"
              :loading="sendingNow === `change-${detail.key}`"
              :disabled="sendingNow !== null"
              @click="save(detail.key)"
            />
            <button
              type="button"
              class="link-button"
              @click="editing = null"
            >
              Back
            </button>
          </template>
          <template v-else>
            <span>{{ detail.words }}</span>
            <small
              v-if="detail.by === 'owner'"
              class="muted"
            > (you changed it)</small>
            <button
              type="button"
              class="link-button"
              @click="edit(detail)"
            >
              Change
            </button>
          </template>
        </dd>
      </template>
    </dl>

    <div v-if="order.missing.length">
      <p>
        <strong>Still missing:</strong>
        {{ order.missing.map((each) => each.label).join(', ') }}
      </p>
    </div>

    <div v-if="waiting && order.questions_text">
      <p>
        {{ order.questions_sent ? 'You sent these questions. Paste the answer when it comes.' : 'Ask the client these questions:' }}
      </p>
      <CopyText
        :text="order.questions_text"
        what="the questions"
        :then="`Now send them to ${client}.`"
      />
      <div class="buttons">
        <Button
          v-if="!order.questions_sent"
          label="I sent them"
          size="small"
          :loading="sendingNow === 'sent'"
          :disabled="sendingNow !== null"
          @click="send('sent', () => questionsSent(companyId, enquiryId))"
        />
        <Button
          v-if="!pasting"
          label="Paste the client's answer"
          size="small"
          severity="secondary"
          outlined
          @click="pasting = true"
        />
      </div>
    </div>
    <div
      v-else-if="!reading && !pasting"
      class="buttons"
    >
      <button
        type="button"
        class="link-button"
        @click="pasting = true"
      >
        Paste a new message of the client
      </button>
    </div>

    <div
      v-if="pasting"
      class="paste"
    >
      <label :for="`answer-${enquiryId}`">What did the client answer?</label>
      <Textarea
        :id="`answer-${enquiryId}`"
        v-model="answer"
        rows="4"
        maxlength="4000"
        auto-resize
      />
      <div class="buttons">
        <Button
          label="Give it to the Receptionist"
          size="small"
          :loading="sendingNow === 'answer'"
          :disabled="sendingNow !== null || !answer.trim()"
          @click="paste"
        />
        <Button
          label="Back"
          size="small"
          severity="secondary"
          outlined
          @click="pasting = false"
        />
      </div>
    </div>

    <div v-if="order.for_the_owner">
      <p><strong>What the client asked you:</strong></p>
      <blockquote>{{ order.for_the_owner }}</blockquote>
    </div>

    <ul
      v-if="messages.length"
      class="messages"
    >
      <li
        v-for="message in messages"
        :key="message.id"
      >
        <small class="muted">{{ message.by === 'client' ? client : 'You' }}:</small>
        {{ message.text }}
      </li>
    </ul>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.order {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.details {
  display: grid;
  grid-template-columns: minmax(6rem, max-content) 1fr;
  gap: 0.375rem 1rem;
  margin: 0;
}

@media (max-width: 30rem) {
  .details {
    grid-template-columns: 1fr;
    gap: 0;
  }

  dd {
    margin-bottom: 0.5rem;
  }
}

dt {
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.75rem;
  overflow-wrap: anywhere;
}

dd input {
  min-width: 0;
  flex: 1 1 10rem;
}

.paste {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
}

.messages {
  margin: 0;
  padding-left: 1rem;
}

blockquote {
  margin: 0;
  flex-basis: 100%;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
