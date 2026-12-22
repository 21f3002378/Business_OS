<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { computed, onMounted, ref } from 'vue'

import {
  deliverNow,
  deliveryAnswer,
  deliveryChanges,
  deliveryOk,
  deliverySent,
  getDelivery,
} from '@/api/clientWork.js'
import CopyText from '@/components/common/CopyText.vue'
import { formatDay } from '@/lib/format.js'

/**
 * The finished work on its way to the client (S33-02): the message to copy, "I sent it", the
 * client's answer pasted in and sorted, and then the owner's own step: yes, or changes. The app
 * sends nothing, and no sentence of a client moves anything by itself.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  enquiryId: { type: String, required: true },
  client: { type: String, required: true },
  /** To look at: the Delivery manager writes the message after the work was accepted */
  currency: { type: String, default: '' },
})

const emit = defineEmits(['changed'])

const SORTS = {
  ok: 'It sounds like a yes.',
  changes: 'It sounds like the client wants changes.',
  question: 'The client asks something. Please answer it yourself.',
  complaint: 'The client sounds unhappy. Please read it yourself.',
  not_sure: 'It is not clear what the client wants. Please read it yourself.',
}
const STATES = {
  drafted: ['Ready to send', 'info'],
  sent: ['Sent', 'warn'],
  no_answer: ['No answer yet', 'warn'],
  ok: ['The client said yes', 'success'],
  changes: ['Changes asked', 'secondary'],
}

const panel = ref(null)
const error = ref('')
const busy = ref(null)
const pasting = ref(null)
const answer = ref('')
const choosing = ref(null)
const amount = ref('')

onMounted(load)

async function load() {
  try {
    panel.value = await getDelivery(props.companyId, props.enquiryId)
  } catch (e) {
    error.value = e.message
  }
}

/**
 * @param {string} name
 * @param {() => Promise<import('@/api/clientWork.js').DeliveryPanel>} request
 * @param {() => void} [after]
 */
async function act(name, request, after) {
  if (busy.value) return
  busy.value = name
  error.value = ''
  try {
    panel.value = await request()
    if (after) after()
    emit('changed')
  } catch (e) {
    error.value = e.message
    await load()
  } finally {
    busy.value = null
  }
}

const open = computed(() =>
  (panel.value?.deliveries ?? []).filter((each) => ['sent', 'no_answer'].includes(each.state)),
)

/** More rounds than the quote has: the owner says free, or what it costs. */
const costs = (each) => each.round >= (panel.value?.rounds_included ?? 0)

function giveChanges(each) {
  if (costs(each)) {
    choosing.value = each.id
    return
  }
  act(`changes-${each.id}`, () => deliveryChanges(props.companyId, each.id))
}

function charge(each) {
  const minor = Math.round(Number(amount.value) * 100)
  act(
    `changes-${each.id}`,
    () => deliveryChanges(props.companyId, each.id, { extra_minor: minor }),
    () => {
      choosing.value = null
      amount.value = ''
    },
  )
}

const paste = (each) =>
  act(
    `answer-${each.id}`,
    () => deliveryAnswer(props.companyId, each.id, answer.value.trim()),
    () => {
      answer.value = ''
      pasting.value = null
    },
  )
</script>

<template>
  <section
    class="delivery"
    :aria-label="`Delivery to ${client}`"
  >
    <p
      v-if="panel && !panel.deliveries.length"
      class="muted"
    >
      The message for the client is written when the last step of the work is accepted.
    </p>

    <article
      v-for="each in panel?.deliveries ?? []"
      :key="each.id"
      class="round"
    >
      <header>
        <strong>{{ each.label }}</strong>
        <Tag
          :value="STATES[each.state][0]"
          :severity="STATES[each.state][1]"
        />
        <small
          v-if="each.sent_on"
          class="muted"
        >Sent {{ formatDay(each.sent_on) }}</small>
      </header>

      <template v-if="each.state === 'drafted'">
        <CopyText
          :text="each.text"
          :what="`the message for ${client}`"
          :then="`Now send it to ${client}, with the link of the work.`"
        />
        <p
          v-if="each.link"
          class="link"
        >
          Link of the work: <a
            :href="each.link"
            target="_blank"
            rel="noopener noreferrer"
          >{{ each.link }}</a>
        </p>
        <Button
          label="I sent it"
          size="small"
          :loading="busy === `sent-${each.id}`"
          :disabled="busy !== null"
          @click="act(`sent-${each.id}`, () => deliverySent(companyId, each.id))"
        />
      </template>

      <template v-else-if="open.includes(each)">
        <p
          v-if="each.nudge"
          class="muted"
        >
          No answer for {{ each.waiting_days }} days. A reminder that you can send:
        </p>
        <CopyText
          v-if="each.nudge"
          :text="each.nudge"
          :what="`the reminder for ${client}`"
          :then="`Now send it to ${client}.`"
        />
        <template v-if="each.client_words">
          <p><strong>The client wrote:</strong></p>
          <blockquote>{{ each.client_words }}</blockquote>
          <p v-if="each.sorted_as">
            {{ SORTS[each.sorted_as] }}
          </p>
          <p
            v-else
            class="muted"
          >
            The Delivery manager is reading it.
          </p>
        </template>
        <Message
          v-if="each.sorted_as === 'complaint'"
          severity="warn"
        >
          This was not sorted by the AI alone: the words of the client say it is a complaint.
        </Message>

        <div
          v-if="pasting === each.id"
          class="paste"
        >
          <label :for="`answer-${each.id}`">What did the client write back?</label>
          <Textarea
            :id="`answer-${each.id}`"
            v-model="answer"
            rows="3"
            maxlength="12000"
            auto-resize
          />
          <div class="buttons">
            <Button
              label="Give it to the Delivery manager"
              size="small"
              :loading="busy === `answer-${each.id}`"
              :disabled="busy !== null || !answer.trim()"
              @click="paste(each)"
            />
            <Button
              label="Back"
              size="small"
              severity="secondary"
              outlined
              @click="pasting = null"
            />
          </div>
        </div>
        <div
          v-else
          class="buttons"
        >
          <Button
            label="The client said yes"
            size="small"
            :loading="busy === `ok-${each.id}`"
            :disabled="busy !== null"
            @click="act(`ok-${each.id}`, () => deliveryOk(companyId, each.id))"
          />
          <Button
            label="Give the changes to the editor"
            size="small"
            severity="secondary"
            :loading="busy === `changes-${each.id}`"
            :disabled="busy !== null"
            @click="giveChanges(each)"
          />
          <Button
            :label="each.client_words ? 'Paste a new answer' : 'Paste the client\'s answer'"
            size="small"
            severity="secondary"
            outlined
            @click="pasting = each.id"
          />
        </div>

        <div
          v-if="choosing === each.id"
          class="costs"
        >
          <p>
            This is more rounds than the quote has ({{ panel.rounds_included }}). Is the extra work
            free, or does the client pay for it?
          </p>
          <div class="buttons">
            <Button
              label="It is free"
              size="small"
              severity="secondary"
              :loading="busy === `changes-${each.id}`"
              :disabled="busy !== null"
              @click="
                act(
                  `changes-${each.id}`,
                  () => deliveryChanges(companyId, each.id, { free: true }),
                  () => (choosing = null),
                )
              "
            />
            <label :for="`amount-${each.id}`">The client pays</label>
            <InputText
              :id="`amount-${each.id}`"
              v-model="amount"
              inputmode="decimal"
              size="small"
              :placeholder="currency"
            />
            <Button
              label="Add it to the last bill"
              size="small"
              :loading="busy === `changes-${each.id}`"
              :disabled="busy !== null || !(Number(amount) > 0)"
              @click="charge(each)"
            />
          </div>
        </div>
      </template>
    </article>

    <Button
      v-if="panel?.can_deliver_now && !panel.deliveries.some((each) => each.state === 'drafted')"
      label="The work is finished: write the message"
      size="small"
      severity="secondary"
      outlined
      :loading="busy === 'now'"
      :disabled="busy !== null"
      @click="act('now', () => deliverNow(companyId, panel.quote_id))"
    />

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.delivery {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.round {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
}

header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.75rem;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
}

.paste {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.link {
  margin: 0;
  overflow-wrap: anywhere;
}

blockquote {
  margin: 0;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
