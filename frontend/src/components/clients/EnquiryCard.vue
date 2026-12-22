<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import {
  answerQuote,
  clientSaidYes,
  markPartDone,
  prepareInvoice,
  prepareQuote,
} from '@/api/clientWork.js'
import ChooseLines from '@/components/clients/ChooseLines.vue'
import DeliveryPanel from '@/components/clients/DeliveryPanel.vue'
import JobBoard from '@/components/clients/JobBoard.vue'
import OrderCut from '@/components/clients/OrderCut.vue'
import OrderDoubts from '@/components/clients/OrderDoubts.vue'
import OrderReview from '@/components/clients/OrderReview.vue'
import OrderFiles from '@/components/clients/OrderFiles.vue'
import VoiceConsents from '@/components/clients/VoiceConsents.vue'
import OrderPanel from '@/components/clients/OrderPanel.vue'
import QuoteSheet from '@/components/clients/QuoteSheet.vue'
import CopyText from '@/components/common/CopyText.vue'
import MoneyCameIn from '@/components/money/MoneyCameIn.vue'
import WhatsAppButton from '@/components/common/WhatsAppButton.vue'
import { PART_LABELS, askedLine, stageOf } from '@/lib/clientWork.js'
import { formatDay, formatMoney } from '@/lib/format.js'

/** One client from the enquiry to the last payment, with the next step as a button. */

const props = defineProps({
  companyId: { type: String, required: true },
  enquiry: {
    type: /** @type {import('vue').PropType<import('@/api/clientWork.js').Enquiry>} */ (Object),
    required: true,
  },
  /** Lines of the price list that are in use */
  items: { type: Array, required: true },
  currency: { type: String, required: true },
  /** False: the AI may not read texts of this company, so the owner chooses the lines */
  aiReads: { type: Boolean, required: true },
})

const emit = defineEmits(['changed', 'open'])

const quote = computed(() => props.enquiry.quote)
const stage = computed(() => props.enquiry.stage)
const tag = computed(() => stageOf(props.enquiry))
const orderOpen = computed(() =>
  ['reading', 'waiting_for_client', 'needs_owner'].includes(stage.value),
)
const showOrder = ref(false)
const showFiles = ref(false)
const showDoubts = ref(false)
const showVoices = ref(false)
const showCut = ref(false)
const showReview = ref(false)
const isVideo = computed(() => Boolean(props.enquiry.order?.form_key?.startsWith('order_video')))
const showDelivery = ref(false)
const isJob = computed(() => ['job', 'finished'].includes(stage.value))
/** A quote can be prepared: there is none, or the last one does not count any more. */
const wantsQuote = computed(
  () =>
    ['new', 'declined', 'replaced'].includes(stage.value) ||
    (stage.value === 'quoted' && quote.value.too_old),
)

const money = (amount) => formatMoney(amount, props.currency)

const choosing = ref(false)
/** How the client pays: all before the work, in parts (the proposal), or all after it. */
const paymentWay = ref('parts')
const WAYS = [
  { key: 'before', label: 'All before the work' },
  { key: 'parts', label: 'In parts' },
  { key: 'after', label: 'All after the work' },
]
const showText = ref(false)
const showQuote = ref(false)
/** The pieces of the job: the plan, and then the board. */
const showWork = ref(false)
/** The id of the part whose invoice is open. */
const shownInvoice = ref(null)
/** The name of the request that is on its way. */
const sending = ref(null)
const error = ref('')
/** True when a post is missing: the way forward is the Team page. */
const missingPost = ref(false)

/**
 * @param {string} name
 * @param {() => Promise<unknown>} request
 */
async function send(name, request) {
  // A double click arrives before the button is drawn as busy
  if (sending.value) return
  sending.value = name
  error.value = ''
  missingPost.value = false
  try {
    await request()
    choosing.value = false
  } catch (e) {
    error.value = e.message
    missingPost.value = e.code === 'post_missing'
  } finally {
    sending.value = null
    // Also after an error: somebody else may have done it already
    emit('changed')
  }
}

/** @param {{ item_id: string, quantity: string }[] | null} lines */
const prepare = (lines) =>
  send('prepare', () => prepareQuote(props.companyId, props.enquiry.id, lines, paymentWay.value))

/** @param {'accepted' | 'declined'} answer */
const answer = (answer) =>
  send(answer, () =>
    answerQuote(props.companyId, quote.value.id, {
      answer,
      even_if_late: answer === 'accepted' && quote.value.too_old,
    }),
  )

/** @param {import('@/api/clientWork.js').JobPart} part */
function stateOfPart(part) {
  if (part.invoice_number) {
    const what = `Invoice ${part.invoice_number} of ${formatDay(part.invoiced_on)}`
    if (!part.open_minor) return `${what}, paid`
    const open = part.open_minor < part.amount_minor ? `${money(part.open_minor)} still open` : 'not paid yet'
    return `${what}, ${open}`
  }
  if (part.invoice_asked) return 'The invoice is being prepared. You find it on Home, under "Needs you".'
  return part.done_on ? 'Done, and no invoice yet' : null
}

const doneLabel = { middle: 'Half of the work is done', end: 'The work is finished' }
</script>

<template>
  <article
    :id="`enquiry-${enquiry.id}`"
    class="panel enquiry"
    :aria-label="`Enquiry of ${enquiry.client}`"
  >
    <header>
      <div>
        <h3>{{ enquiry.client }}</h3>
        <small class="muted">
          {{ formatDay(enquiry.received_on) }}
          <template v-if="quote"> · Quote {{ quote.number }} · {{ money(quote.total_minor) }}</template>
        </small>
        <small
          v-if="enquiry.internal && enquiry.asked"
          class="muted asked"
        >{{ askedLine(enquiry.asked) }}</small>
      </div>
      <div class="tags">
        <Tag
          v-if="enquiry.internal"
          value="Internal"
          severity="secondary"
        />
        <Tag
          :value="tag.label"
          :severity="tag.severity"
        />
      </div>
    </header>

    <OrderPanel
      v-if="enquiry.order && (orderOpen || showOrder)"
      :company-id="companyId"
      :enquiry-id="enquiry.id"
      :client="enquiry.client"
      :order="enquiry.order"
      :messages="enquiry.messages"
      @changed="emit('changed')"
    />
    <p v-if="stage === 'preparing'">
      Your employees prepare a quote now. It comes to you for approval.
    </p>
    <p v-else-if="stage === 'to_approve'">
      The quote is ready. Nothing goes out before you have approved it.
    </p>
    <Message
      v-else-if="stage === 'needs_help'"
      severity="warn"
    >
      {{ enquiry.stuck?.reason ?? 'Nobody can go on without you.' }}
    </Message>
    <p v-else-if="stage === 'quoted' && quote.too_old">
      The quote was valid until {{ formatDay(quote.valid_until) }}, and the client has not answered.
    </p>
    <div
      v-else-if="stage === 'quoted' && quote.follow_up"
      class="follow-up"
    >
      <p>Nobody has answered this quote for some days. You may ask the client:</p>
      <CopyText
        :text="quote.follow_up"
        what="the question"
        :then="`Now send it to ${enquiry.client}.`"
      />
      <WhatsAppButton
        :contact-id="enquiry.contact_id"
        :name="enquiry.client"
        :text="quote.follow_up"
      />
    </div>
    <p v-else-if="stage === 'quoted'">
      Copy the letter and send it, if you have not done so. The quote is valid until
      {{ formatDay(quote.valid_until) }}.
    </p>

    <ol
      v-if="isJob"
      class="parts"
    >
      <li
        v-for="part in quote.parts"
        :key="part.id"
      >
        <div class="part">
          <span>{{ PART_LABELS[part.key] }}</span>
          <span class="amount">{{ money(part.amount_minor) }}</span>
        </div>
        <small
          v-if="stateOfPart(part)"
          class="muted"
        >{{ stateOfPart(part) }}</small>
        <div
          v-if="
            part.is_next ||
              part.waits_for_client ||
              part.invoice_number ||
              (part.done_on && !part.invoice_asked)
          "
          class="buttons"
        >
          <Button
            v-if="part.waits_for_client"
            label="The client said yes to this part"
            size="small"
            :loading="sending === part.id"
            :disabled="sending !== null"
            @click="send(part.id, () => clientSaidYes(companyId, part.id))"
          />
          <Button
            v-if="part.is_next"
            :label="doneLabel[part.key]"
            size="small"
            :loading="sending === part.id"
            :disabled="sending !== null"
            @click="send(part.id, () => markPartDone(companyId, part.id))"
          />
          <Button
            v-else-if="!part.invoice_number"
            label="Prepare the invoice"
            size="small"
            severity="secondary"
            outlined
            :loading="sending === part.id"
            :disabled="sending !== null"
            @click="send(part.id, () => prepareInvoice(companyId, part.id))"
          />
          <MoneyCameIn
            v-if="part.bill_id && part.open_minor"
            :company-id="companyId"
            :bill-id="part.bill_id"
            :open-minor="part.open_minor"
            :currency="currency"
            :what="`invoice ${part.invoice_number} of ${enquiry.client}`"
            @paid="emit('changed')"
          />
          <button
            v-if="part.invoice_text"
            type="button"
            class="link-button"
            :aria-expanded="shownInvoice === part.id"
            @click="shownInvoice = shownInvoice === part.id ? null : part.id"
          >
            {{ shownInvoice === part.id ? 'Hide the invoice' : 'Show the invoice' }}
          </button>
        </div>
        <CopyText
          v-if="shownInvoice === part.id"
          class="opened"
          :text="part.invoice_text"
          :what="`invoice ${part.invoice_number}`"
          :then="`Now send it to ${enquiry.client}.`"
        />
      </li>
    </ol>

    <template v-if="isJob && quote">
      <button
        type="button"
        class="link-button"
        :aria-expanded="showWork"
        @click="showWork = !showWork"
      >
        {{ showWork ? 'Hide the work of this job' : 'The work of this job' }}
      </button>
      <JobBoard
        v-if="showWork"
        :company-id="companyId"
        :quote-id="quote.id"
      />
      <button
        type="button"
        class="link-button"
        :aria-expanded="showDelivery"
        @click="showDelivery = !showDelivery"
      >
        {{ showDelivery ? 'Hide the delivery' : 'Delivery and changes' }}
      </button>
      <DeliveryPanel
        v-if="showDelivery"
        :company-id="companyId"
        :enquiry-id="enquiry.id"
        :client="enquiry.client"
        :currency="currency"
        @changed="emit('changed')"
      />
    </template>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
      <RouterLink
        v-if="missingPost"
        :to="{ name: 'team' }"
      >
        Open the Team page
      </RouterLink>
    </Message>

    <label
      v-if="wantsQuote || stage === 'needs_help'"
      class="way"
    >
      <span class="muted">How will the client pay?</span>
      <select v-model="paymentWay">
        <option
          v-for="way in WAYS"
          :key="way.key"
          :value="way.key"
        >{{ way.label }}</option>
      </select>
    </label>

    <ChooseLines
      v-if="choosing"
      :items="items"
      :currency="currency"
      :sending="sending === 'prepare'"
      @choose="prepare"
      @back="choosing = false"
    />
    <div
      v-else
      class="buttons"
    >
      <Button
        v-if="stage === 'to_approve'"
        label="Look at the quote"
        size="small"
        @click="emit('open', enquiry.task_id)"
      />
      <template v-if="stage === 'quoted'">
        <Button
          :label="quote.too_old ? 'The client said yes, and I accept it' : 'The client said yes'"
          size="small"
          :severity="quote.too_old ? 'secondary' : undefined"
          :outlined="quote.too_old"
          :loading="sending === 'accepted'"
          :disabled="sending !== null"
          @click="answer('accepted')"
        />
        <Button
          label="The client said no"
          size="small"
          severity="secondary"
          outlined
          :loading="sending === 'declined'"
          :disabled="sending !== null"
          @click="answer('declined')"
        />
      </template>
      <template v-if="wantsQuote || stage === 'needs_help'">
        <Button
          v-if="aiReads || stage === 'needs_help'"
          :label="
            stage === 'needs_help' ? 'Try again' : quote ? 'Prepare a new quote' : 'Prepare a quote'
          "
          size="small"
          :severity="stage === 'needs_help' ? 'secondary' : undefined"
          :outlined="stage === 'needs_help'"
          :loading="sending === 'prepare'"
          :disabled="sending !== null || !items.length"
          @click="prepare(null)"
        />
        <Button
          label="Choose the lines myself"
          size="small"
          :severity="aiReads && stage !== 'needs_help' ? 'secondary' : undefined"
          :outlined="aiReads && stage !== 'needs_help'"
          :disabled="sending !== null || !items.length"
          @click="choosing = true"
        />
      </template>
      <button
        v-if="['preparing', 'needs_help'].includes(stage)"
        type="button"
        class="link-button"
        @click="emit('open', enquiry.task_id)"
      >
        Who does what
      </button>
      <button
        type="button"
        class="link-button"
        :aria-expanded="showFiles"
        @click="showFiles = !showFiles"
      >
        {{ showFiles ? 'Hide the files' : 'Files' }}
      </button>
      <button
        v-if="isVideo"
        type="button"
        class="link-button"
        :aria-expanded="showDoubts"
        @click="showDoubts = !showDoubts"
      >
        {{ showDoubts ? 'Hide the doubts' : 'Doubts' }}
      </button>
      <button
        v-if="isVideo"
        type="button"
        class="link-button"
        :aria-expanded="showVoices"
        @click="showVoices = !showVoices"
      >
        {{ showVoices ? 'Hide the voices' : 'Voices' }}
      </button>
      <button
        v-if="isVideo"
        type="button"
        class="link-button"
        :aria-expanded="showCut"
        @click="showCut = !showCut"
      >
        {{ showCut ? 'Hide the cut' : 'The cut' }}
      </button>
      <button
        v-if="isVideo"
        type="button"
        class="link-button"
        :aria-expanded="showReview"
        @click="showReview = !showReview"
      >
        {{ showReview ? 'Hide the client view' : 'Client view' }}
      </button>
      <button
        v-if="enquiry.order && !orderOpen"
        type="button"
        class="link-button"
        :aria-expanded="showOrder"
        @click="showOrder = !showOrder"
      >
        {{ showOrder ? 'Hide the order' : 'Show the order' }}
      </button>
      <button
        type="button"
        class="link-button"
        :aria-expanded="showText"
        @click="showText = !showText"
      >
        {{ showText ? 'Hide the enquiry' : 'Show the enquiry' }}
      </button>
      <button
        v-if="quote"
        type="button"
        class="link-button"
        :aria-expanded="showQuote"
        @click="showQuote = !showQuote"
      >
        {{ showQuote ? 'Hide the quote' : 'Show the quote' }}
      </button>
    </div>
    <OrderFiles
      v-if="showFiles"
      class="opened"
      :company-id="companyId"
      :order-id="enquiry.id"
    />
    <VoiceConsents
      v-if="showVoices && isVideo"
      class="opened"
      :company-id="companyId"
      :contact-id="enquiry.contact_id"
    />
    <OrderDoubts
      v-if="showDoubts && isVideo"
      class="opened"
      :company-id="companyId"
      :order-id="enquiry.id"
    />
    <OrderCut
      v-if="showCut && isVideo"
      class="opened"
      :company-id="companyId"
      :order-id="enquiry.id"
    />
    <OrderReview
      v-if="showReview && isVideo"
      class="opened"
      :company-id="companyId"
      :order-id="enquiry.id"
    />
    <blockquote v-if="showText">
      {{ enquiry.text }}
    </blockquote>
    <QuoteSheet
      v-if="showQuote && quote"
      class="opened"
      :quote="quote"
      :currency="currency"
      :client="enquiry.client"
      can-copy
    />
  </article>
</template>

<style scoped>
.enquiry {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1rem 1.25rem;
}

header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.5rem 1rem;
}

h3 {
  overflow-wrap: anywhere;
}

/* Who asked for an internal order, under the day */
.asked {
  display: block;
}

header .tags {
  display: flex;
  gap: 0.4rem;
  align-items: center;
}

header :deep(.p-tag) {
  flex-shrink: 0;
}

.parts {
  margin: 0;
  padding: 0;
  list-style: none;
}

.parts li {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.625rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.part {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  font-weight: 500;
}

.buttons {
  gap: 0.5rem 1rem;
}

.opened {
  padding-top: 0.5rem;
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
