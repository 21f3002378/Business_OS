<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, nextTick, ref, useId } from 'vue'

import { decide } from '@/api/approvals.js'
import CashAfter from '@/components/CashAfter.vue'
import PurchaseLines from '@/components/PurchaseLines.vue'
import { formatMoment } from '@/lib/format.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** One request of the CEO: what exactly, for how much, what is left, and three answers. */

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
const example = computed(() => card.value.orders?.[0]?.lines[0]?.name ?? 'first item')
const warnings = computed(() => [...(card.value.over_limit ?? []), ...(card.value.warnings ?? [])])
const waits = computed(() => props.approval.status === 'pending')

const CLOSED = {
  approved: { text: 'You approved this.', severity: 'success' },
  by_rule: { text: 'This was done because your rule allows it.', severity: 'success' },
  rejected: { text: 'You said no. Nothing was ordered.', severity: 'secondary' },
  changed: { text: 'You asked for a change. Nothing was ordered.', severity: 'secondary' },
  outdated: { text: 'Something changed, so nothing was ordered.', severity: 'warn' },
  expired: { text: 'Nobody answered in time. Nothing was ordered.', severity: 'secondary' },
  withdrawn: { text: 'This was closed. Nothing was ordered.', severity: 'secondary' },
}
const closed = computed(() => {
  const { text, severity } = CLOSED[props.approval.status] ?? CLOSED.withdrawn
  const more = props.approval.outcome?.headline ?? props.approval.reason
  return { text: more ? `${text} ${more}` : text, severity }
})

const showWhy = ref(false)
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
    const words = decision === 'approve' ? undefined : reason.value.trim()
    emit('decided', await decide(props.companyId, props.approval.id, decision, words))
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
        {{ who }} asks you, {{ formatMoment(approval.created_at) }}.
        <template v-if="approval.round > 1">This is a new version of an earlier request.</template>
      </small>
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
      :severity="closed.severity"
    >
      {{ closed.text }}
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
        <small
          v-if="writing === 'change'"
          class="field-help"
        >
          This request is closed and nothing is ordered. {{ who }} reads your words and sends you a
          new request. For example: “half the {{ example }}”.
        </small>
        <div class="buttons">
          <Button
            type="submit"
            :label="writing === 'change' ? 'Send the change' : 'Reject it'"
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
          label="Approve"
          :loading="sending === 'approve'"
          @click="send('approve')"
        />
        <Button
          label="Change"
          severity="secondary"
          outlined
          :disabled="sending !== null"
          @click="write('change')"
        />
        <Button
          label="Reject"
          severity="danger"
          outlined
          :disabled="sending !== null"
          @click="write('reject')"
        />
      </div>
      <small class="muted">
        If you approve, BusinessOS writes down these orders and the money you promise. It sends
        nothing: you still place the orders with the suppliers yourself.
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
