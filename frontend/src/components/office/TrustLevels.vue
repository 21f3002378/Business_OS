<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'
import { ref, useId } from 'vue'

import { changeTrust } from '@/api/members.js'
import { formatCount, formatMoney } from '@/lib/format.js'

/**
 * How much one employee may do without asking, for each kind of work (decision D82). Up goes
 * one step at a time, after a look at the record. Down takes one click. Owner only.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  memberId: { type: String, required: true },
  name: { type: String, required: true },
  trust: {
    type: /** @type {import('vue').PropType<import('@/api/members.js').Trust[]>} */ (Array),
    required: true,
  },
  currency: { type: String, required: true },
})

const emit = defineEmits(['changed'])

const amountId = useId()

/** @param {number | null} minor */
const money = (minor) => formatMoney(minor, props.currency)

/** @param {import('@/api/members.js').Trust} one */
function levelOf(one) {
  const { level, limit_amount_minor: limit } = one
  if (level === 'refuse') return `${props.name} never does this.`
  if (level === 'ask') return `${props.name} asks you every time.`
  const upTo = limit === null ? '' : `, up to ${money(limit)}`
  const above = limit === null ? '' : ` Above that, ${props.name} asks you.`
  return level === 'report'
    ? `${props.name} does it without asking and tells you${upTo}.${above}`
    : `${props.name} does it without asking${upTo}. You find it under Control, Decisions.${above}`
}

/** @param {import('@/api/members.js').Trust} one */
function recordOf({ record }) {
  const parts = [
    record.approved && `${formatCount(record.approved)} approved`,
    record.changed && `${formatCount(record.changed)} changed`,
    record.rejected && `${formatCount(record.rejected)} rejected`,
    record.done_alone && `${formatCount(record.done_alone)} done without asking`,
    record.marked_wrong && `${formatCount(record.marked_wrong)} marked as wrong`,
  ].filter(Boolean)
  return parts.length ? `So far: ${parts.join(', ')}.` : `${props.name} has not asked for this yet.`
}

/** The rule for everybody is stricter than the amount here. @param {import('@/api/members.js').Trust} one */
const lowerForAll = (one) =>
  one.general_limit_minor !== null &&
  one.level !== 'ask' &&
  (one.limit_amount_minor === null || one.general_limit_minor < one.limit_amount_minor)

const UP = { report: 'Do it and tell me', allow: 'Do it without telling me' }

/** What the owner is about to allow: which work, which level. */
const asked = ref(/** @type {{ key: string, level: 'report' | 'allow' } | null} */ (null))
/** In whole rupees (or another currency's main unit). */
const amount = ref(null)
/** The work whose change is on its way to the server. */
const sending = ref(null)
const error = ref({ key: '', text: '' })

/** @param {import('@/api/members.js').Trust} one @param {'report' | 'allow'} level */
function ask(one, level) {
  asked.value = { key: one.tool_key, level }
  amount.value = one.limit_amount_minor === null ? null : one.limit_amount_minor / 100
  error.value = { key: '', text: '' }
}

/** @param {import('@/api/members.js').Trust} one @param {'ask' | 'report' | 'allow'} level */
async function change(one, level, limit = null) {
  if (sending.value) return
  sending.value = one.tool_key
  error.value = { key: '', text: '' }
  try {
    await changeTrust(props.companyId, props.memberId, {
      tool_key: one.tool_key,
      level,
      limit_amount_minor: limit,
    })
    asked.value = null
    emit('changed')
  } catch (e) {
    error.value = { key: one.tool_key, text: e.message }
  } finally {
    sending.value = null
  }
}

/** @param {import('@/api/members.js').Trust} one */
const allow = (one) =>
  change(one, asked.value.level, one.costs_money ? Math.round(amount.value * 100) : null)
</script>

<template>
  <section class="trust">
    <h3>What {{ name }} may do alone</h3>
    <div
      v-for="one in trust"
      :key="one.tool_key"
      class="one"
    >
      <h4>{{ one.label }}</h4>
      <p>{{ levelOf(one) }}</p>
      <p
        v-if="lowerForAll(one)"
        class="muted"
      >
        Your rule for everybody has a lower amount, {{ money(one.general_limit_minor) }}. That one
        counts.
      </p>
      <p class="muted">
        {{ recordOf(one) }}
      </p>
      <p
        v-if="one.why_not"
        class="muted"
      >
        {{ one.why_not }}
      </p>

      <form
        v-if="asked?.key === one.tool_key"
        class="ask"
        @submit.prevent="allow(one)"
      >
        <p v-if="asked.level === 'report'">
          From then on {{ name }} does this without your yes. You read it on the home screen and in
          the morning brief.
        </p>
        <p v-else>
          From then on {{ name }} does this without your yes, and does not tell you. You find it only
          under Control, Decisions.
        </p>
        <div
          v-if="one.costs_money"
          class="field"
        >
          <label :for="`${amountId}-${one.tool_key}`">Only up to this amount each time</label>
          <InputNumber
            v-model="amount"
            :input-id="`${amountId}-${one.tool_key}`"
            mode="currency"
            :currency="currency"
            locale="en-IN"
            :min="0"
            :max-fraction-digits="2"
            :min-fraction-digits="0"
          />
        </div>
        <div class="buttons">
          <Button
            type="submit"
            label="Yes, from now on"
            size="small"
            :loading="sending === one.tool_key"
            :disabled="one.costs_money && !amount"
          />
          <Button
            label="Back"
            severity="secondary"
            text
            size="small"
            :disabled="sending !== null"
            @click="asked = null"
          />
        </div>
      </form>
      <div
        v-else
        class="buttons"
      >
        <Button
          v-if="one.next_level"
          :label="UP[one.next_level]"
          size="small"
          severity="secondary"
          outlined
          :disabled="sending !== null"
          @click="ask(one, one.next_level)"
        />
        <Button
          v-if="one.costs_money && (one.level === 'report' || one.level === 'allow')"
          label="Change the amount"
          size="small"
          severity="secondary"
          outlined
          :disabled="sending !== null"
          @click="ask(one, one.level)"
        />
        <Button
          v-if="one.level === 'allow'"
          label="Tell me again"
          size="small"
          severity="secondary"
          outlined
          :loading="sending === one.tool_key"
          @click="change(one, 'report')"
        />
        <Button
          v-if="one.level === 'report' || one.level === 'allow'"
          label="Ask me again"
          size="small"
          severity="secondary"
          outlined
          :loading="sending === one.tool_key"
          @click="change(one, 'ask')"
        />
      </div>
      <Message
        v-if="error.key === one.tool_key"
        severity="error"
      >
        {{ error.text }}
      </Message>
    </div>
  </section>
</template>

<style scoped>
.trust,
.one,
.ask {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.trust {
  gap: 1rem;
}

.ask {
  gap: 0.75rem;
  margin-top: 0.375rem;
  padding: 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
}

h4,
p {
  margin: 0;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
