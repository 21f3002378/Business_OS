<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, nextTick, ref, useId } from 'vue'

import { decide } from '@/api/approvals.js'
import CashAfter from '@/components/results/CashAfter.vue'
import InvoiceSheet from '@/components/clients/InvoiceSheet.vue'
import QuoteSheet from '@/components/clients/QuoteSheet.vue'
import JobDescription from '@/components/home/JobDescription.vue'
import ListenButton from '@/components/common/ListenButton.vue'
import ListProposal from '@/components/home/ListProposal.vue'
import PurchaseLines from '@/components/results/PurchaseLines.vue'
import ReminderTexts from '@/components/results/ReminderTexts.vue'
import SpeakButton from '@/components/common/SpeakButton.vue'
import { endingOf } from '@/lib/decisions.js'
import { formatMoment } from '@/lib/format.js'
import { sayRequest } from '@/lib/readAloud.js'
import { requestWords } from '@/lib/requests.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** One request of an employee: what exactly would happen, and three answers. */

const props = defineProps({
  companyId: { type: String, required: true },
  approval: {
    type: /** @type {import('vue').PropType<import('@/api/approvals.js').Approval>} */ (Object),
    required: true,
  },
})

const emit = defineEmits(['decided', 'open'])

const org = useOrgStore()
const session = useSessionStore()
const reasonId = useId()

const card = computed(() => props.approval.card)
const who = computed(() => org.nameOf(props.approval.requested_by_id))
const words = computed(() => requestWords(card.value))
const warnings = computed(() => [...(card.value.over_limit ?? []), ...(card.value.warnings ?? [])])
const waits = computed(() => props.approval.status === 'pending')

const ending = computed(() => endingOf(props.approval))
const closed = computed(() => {
  const more = props.approval.outcome?.headline ?? props.approval.reason
  return more ? `${ending.value.text} ${more}` : ending.value.text
})

const showWhy = ref(false)
const showEnquiry = ref(false)
/** 'reject' or 'change' while the owner writes a few words. */
const writing = ref(null)
const reason = ref('')
/** The decision that is on its way to the server. */
const sending = ref(null)
const error = ref('')
const input = ref(null)

async function write(decision) {
  writing.value = decision
  reason.value = ''
  error.value = ''
  await nextTick()
  input.value?.$el.focus()
}

/** @param {'approve' | 'reject' | 'change'} decision */
async function send(decision) {
  // A double click arrives before the button is drawn as busy
  if (sending.value) return
  if (decision === 'change' && !reason.value.trim()) {
    error.value = 'Say what should be different.'
    return
  }
  sending.value = decision
  error.value = ''
  try {
    const why = decision === 'approve' ? undefined : reason.value.trim()
    const answered = await decide(props.companyId, props.approval.id, decision, why)
    // Somebody may have joined the team
    if (card.value.work) org.load(props.companyId, { force: true })
    emit('decided', answered)
    writing.value = null
  } catch (e) {
    error.value = e.message
    // Decided in another window: show what it is now
    if (e.status === 409) emit('decided', null)
  } finally {
    sending.value = null
  }
}
</script>

<template>
  <article class="approval">
    <div>
      <p class="headline">
        {{ approval.summary }}
      </p>
      <p v-if="card.reasons">
        {{ card.reasons }}
      </p>
      <small class="muted">
        {{ who }} {{ approval.status === 'by_rule' ? 'did this without asking' : 'asks you' }},
        {{ formatMoment(approval.created_at) }}.
        <template v-if="approval.round > 1">This is a new version of an earlier request.</template>
      </small>
      <ListenButton
        v-if="waits && session.isOwner"
        class="listen"
        :sentences="(lang) => sayRequest(approval, who, lang)"
        :is-sample="session.speechAllowed"
      />
    </div>

    <Message
      v-if="card.because"
      :severity="card.question ? 'warn' : 'info'"
    >
      <p>{{ card.because }}</p>
      <p v-if="card.question">
        {{ card.question }}
      </p>
      <ul
        v-else-if="card.changes?.length"
        class="changes"
      >
        <li
          v-for="change in card.changes"
          :key="change"
        >
          {{ change }}
        </li>
      </ul>
    </Message>

    <Message
      v-if="warnings.length"
      severity="warn"
    >
      <ul class="warnings">
        <li
          v-for="warning in warnings"
          :key="warning"
        >
          {{ warning }}
        </li>
      </ul>
    </Message>

    <ListProposal
      v-if="card.list_proposal"
      :proposal="card.list_proposal"
    />
    <JobDescription
      v-if="card.work"
      :job="card"
    />
    <template v-if="card.reminders">
      <ReminderTexts
        :reminders="card.reminders"
        :currency="card.currency"
        :can-copy="waits || ending.done"
      />
      <p
        v-if="card.later"
        class="muted"
      >
        {{ card.later === 1 ? '1 more customer is' : `${card.later} more customers are` }} late. They
        come next time.
      </p>
    </template>
    <template v-if="card.quote">
      <section>
        <button
          type="button"
          class="link-button"
          :aria-expanded="showEnquiry"
          @click="showEnquiry = !showEnquiry"
        >
          {{ showEnquiry ? 'Hide what the client wrote' : 'What did the client write?' }}
        </button>
        <blockquote v-if="showEnquiry">
          {{ card.quote.client_wrote }}
        </blockquote>
      </section>
      <QuoteSheet
        :quote="card.quote"
        :currency="card.currency"
        :client="card.quote.client"
        :can-copy="ending.done"
      />
    </template>
    <InvoiceSheet
      v-if="card.invoice"
      :invoice="card.invoice"
      :currency="card.currency"
      :final-text="ending.done ? (approval.outcome?.text ?? null) : null"
    />
    <PurchaseLines
      v-if="card.orders?.length"
      :orders="card.orders"
      :currency="card.currency"
    />
    <CashAfter
      v-if="card.money"
      :money="card.money"
      :currency="card.currency"
    />

    <section v-if="card.colleagues?.length">
      <button
        type="button"
        class="link-button"
        :aria-expanded="showWhy"
        @click="showWhy = !showWhy"
      >
        {{ showWhy ? 'Hide why' : 'Why?' }}
      </button>
      <ol
        v-if="showWhy"
        class="why"
      >
        <li
          v-for="colleague in card.colleagues"
          :key="colleague.task_id"
        >
          <button
            type="button"
            class="link-button"
            @click="emit('open', colleague.task_id)"
          >
            {{ colleague.name }}, {{ colleague.title }}
          </button>
          <p>{{ colleague.says }}</p>
        </li>
      </ol>
    </section>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <Message
      v-if="!waits"
      :severity="ending.severity"
    >
      {{ closed }}
    </Message>
    <template v-else-if="session.isOwner">
      <form
        v-if="writing"
        class="field"
        @submit.prevent="send(writing)"
      >
        <label :for="reasonId">
          {{ writing === 'change' ? 'What should be different?' : 'Why not? (you may leave this empty)' }}
        </label>
        <Textarea
          :id="reasonId"
          ref="input"
          v-model="reason"
          rows="2"
          maxlength="500"
          auto-resize
        />
        <SpeakButton
          v-model="reason"
          :is-sample="session.speechAllowed"
          :disabled="sending !== null"
          :longest="500"
        />
        <small
          v-if="writing === 'change'"
          class="field-help"
        >
          This request is closed and nothing happens yet. {{ who }} reads your words and sends you a
          new request. For example: “{{ words.example }}”.
        </small>
        <div class="buttons">
          <Button
            type="submit"
            :label="writing === 'change' ? 'Send the change' : words.rejectIt"
            :severity="writing === 'change' ? undefined : 'danger'"
            :loading="sending !== null"
          />
          <Button
            type="button"
            label="Back"
            severity="secondary"
            text
            :disabled="sending !== null"
            @click="writing = null"
          />
        </div>
      </form>
      <div
        v-else
        class="buttons"
      >
        <Button
          :label="words.approve"
          :loading="sending === 'approve'"
          @click="send('approve')"
        />
        <Button
          v-if="words.example"
          label="Change"
          severity="secondary"
          outlined
          :disabled="sending !== null"
          @click="write('change')"
        />
        <Button
          :label="words.reject"
          severity="danger"
          outlined
          :disabled="sending !== null"
          @click="write('reject')"
        />
      </div>
      <small class="muted">
        {{ words.after }}
      </small>
    </template>
  </article>
</template>

<style scoped>
.approval {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  overflow-wrap: anywhere;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}

blockquote {
  margin: 0.5rem 0 0;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  white-space: pre-line;
}

.warnings,
.changes {
  margin: 0;
  padding-left: 1.125rem;
}

.warnings:has(li:only-child) {
  padding-left: 0;
  list-style: none;
}

.why {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0.5rem 0 0;
  padding: 0;
  list-style: none;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
