<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { getLoginUse } from '@/api/use.js'
import { getEntries } from '@/api/wallet.js'
import { formatMoment, plural } from '@/lib/format.js'
import { useCreditsStore } from '@/stores/credits.js'
import { useSessionStore } from '@/stores/session.js'

/** Credits left, every credit that went away, and "Ask for credits". */

const session = useSessionStore()
const credits = useCreditsStore()
const book = ref(null)
const month = ref(null)
getLoginUse().then(
  (found) => (month.value = found),
  () => {},
)
const note = ref('')
const error = ref('')
const busy = ref(false)

async function load() {
  try {
    await credits.load(session.currentCompanyId)
    book.value = await getEntries()
  } catch (e) {
    error.value = e.message
  }
}
watch(() => session.currentCompanyId, load, { immediate: true })

async function ask() {
  busy.value = true
  error.value = ''
  try {
    await credits.ask(note.value)
    note.value = ''
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const WORDS = {
  start: 'Free credits at the start',
  added: 'Credits added',
  correction: 'Correction',
  booked: 'Work',
  given_back: 'Given back',
}
const WORK_NAMES = {
  'inv.restock': 'Restock plan',
  'inv.stock_report': 'Stock report',
  'fin.money_report': 'Money report',
  'an.weekly_numbers': 'Weekly numbers',
  'fin.payment_reminders': 'Payment reminders',
  'cw.quote': 'Quote',
  'cw.invoice': 'Invoice',
  'org.hire': 'Hiring',
  'pm.split_job': 'Splitting a job',
  'org.job_feedback': 'Job feedback',
  'ab.fill_form': 'Filling an order form',
  'ab.write': 'Writing a text',
  'ab.plan_steps': 'Planning steps',
  'ab.check': 'Checking work',
  'ab.chase': 'Reminding a client',
  'ab.sort': 'Sorting a message',
  'ab.answer': 'Answering a question',
  'ab.analyse': 'Looking at the numbers',
  'an.price_check': 'Price check',
  'ab.propose': 'Proposing a change',
  'org.manage': 'The weekly look',
  'social.lead': 'The posts of a week or month',
  'video.edit': 'Leading a video job',
  'media.prepare': 'Preparing a media file',
  'ab.pick_posts': 'Choosing posts',
  'org.own_exam': 'Test of your own post',
}
const nameOf = (kind) => WORK_NAMES[kind] ?? kind
const kinds = computed(() => Object.entries(credits.state?.prices ?? {}))
</script>

<template>
  <section class="page page-narrow">
    <header>
      <h1>Wallet</h1>
      <p
        v-if="credits.state && !credits.state.on"
        class="muted"
      >
        Credits are not switched on yet. Nothing is charged.
      </p>
    </header>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <section v-if="credits.state">
      <p class="big">
        {{ credits.state.credits_left }} credits left
      </p>
      <p
        v-if="credits.state.calls_allowed != null"
        class="today"
      >
        Today: {{ credits.state.calls_today }} of {{ credits.state.calls_allowed }} AI calls
      </p>
      <p
        v-if="month"
        class="month"
      >
        This month, all your companies: {{ month.credits }} credits ({{ plural(month.calls, 'AI call') }})
      </p>
      <p
        v-if="credits.state.low"
        class="muted"
      >
        Only a fifth is left. Ask for more before the work waits.
      </p>
      <p v-if="credits.state.asked">
        You asked for credits. They are added when the payment is seen.
      </p>
      <form
        v-else
        class="row"
        @submit.prevent="ask"
      >
        <label for="wallet-note">A few words (how you paid, or how many)</label>
        <input
          id="wallet-note"
          v-model="note"
          maxlength="300"
          autocomplete="off"
        >
        <Button
          type="submit"
          label="Ask for credits"
          size="small"
          :loading="busy"
        />
      </form>
    </section>
    <section v-if="kinds.length">
      <h2>What work costs</h2>
      <ul>
        <li
          v-for="[kind, price] in kinds"
          :key="kind"
        >
          {{ nameOf(kind) }}: {{ price }}
        </li>
      </ul>
      <p class="muted">
        Looking, approving, writing down and talking to Aditi are free. If you say no, or the work does not
        succeed, the credits come back.
      </p>
    </section>
    <section v-if="book">
      <h2>Every entry</h2>
      <ul class="entries">
        <li
          v-for="(entry, index) in book.entries"
          :key="index"
        >
          <span>{{ WORDS[entry.kind] ?? entry.kind }}<span
            v-if="entry.note"
            class="muted"
          > · {{ entry.note }}</span></span>
          <strong>{{ entry.credits > 0 ? '+' : '' }}{{ entry.credits }}</strong>
          <span class="muted">{{ formatMoment(entry.at) }}</span>
        </li>
      </ul>
    </section>
  </section>
</template>

<style scoped>
.big {
  font-size: 2rem;
  font-weight: 650;
}
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}
.entries {
  padding: 0;
}
.entries li {
  list-style: none;
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.5rem 0;
  border-bottom: 1px solid var(--p-content-border-color, #e5e7eb);
}
</style>
