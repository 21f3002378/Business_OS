<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref } from 'vue'

import { takeStep } from '@/api/members.js'
import StatTile from '@/components/common/StatTile.vue'
import TrustLevels from '@/components/office/TrustLevels.vue'
import { formatCount, formatDay, formatMicros } from '@/lib/format.js'
import { useOrgStore } from '@/stores/org.js'

/** How an AI employee is doing, and what the owner can decide about them. Owner only. */

const props = defineProps({
  companyId: { type: String, required: true },
  memberId: { type: String, required: true },
  name: { type: String, required: true },
  status: { type: String, required: true },
  supervision: {
    type: /** @type {import('vue').PropType<import('@/api/members.js').Supervision>} */ (Object),
    required: true,
  },
})

const emit = defineEmits(['changed'])

const org = useOrgStore()

/** @param {number} count @param {string} one @param {string} [many] */
const counted = (count, one, many = `${one}s`) => `${formatCount(count)} ${count === 1 ? one : many}`

const state = computed(() => {
  const { started_on: started, ended_on: ended } = props.supervision
  if (props.status === 'paused') {
    return `${props.name} is paused and does no work until you say so.`
  }
  if (props.status === 'probation') {
    const since = started ? ` since ${formatDay(started)}` : ''
    return `On probation${since}: ${props.name} asks you before every change.`
  }
  return ended ? `You ended the probation on ${formatDay(ended)}.` : ''
})

const facts = computed(() => {
  const found = props.supervision.evidence
  const answers = [
    found.approved && `${formatCount(found.approved)} approved`,
    found.changed && `${formatCount(found.changed)} changed`,
    found.rejected && `${formatCount(found.rejected)} rejected`,
    found.waiting && `${formatCount(found.waiting)} waiting for you`,
  ].filter(Boolean)
  const marks = [
    found.marked_right && `${formatCount(found.marked_right)} as right`,
    found.marked_wrong && `${formatCount(found.marked_wrong)} as wrong`,
  ].filter(Boolean)
  return [
    `${counted(found.done, 'task')} finished.`,
    answers.length && `Requests to you: ${answers.join(', ')}.`,
    found.corrected &&
      `In ${counted(found.corrected, 'task')} the app found a mistake before you saw it, and corrected it.`,
    marks.length ? `You marked ${marks.join(' and ')}.` : 'You have not marked any work yet.',
  ].filter(Boolean)
})

/** Results, only where there are enough cases to say something. */
const results = computed(() => {
  const found = props.supervision.performance
  if (!found) return []
  return [
    found.answered !== null && {
      label: 'Approved at once',
      value: `${formatCount(found.approved_at_once)} of ${formatCount(found.answered)}`,
    },
    found.marked !== null && {
      label: 'Marked as right',
      value: `${formatCount(found.marked_right)} of ${formatCount(found.marked)}`,
    },
    found.cost_micros > 0 && {
      label: 'Cost of the AI this month',
      value: `about ${formatMicros(found.cost_micros)}`,
    },
  ].filter(Boolean)
})

const BUTTONS = {
  end_probation: { label: 'End probation' },
  pause: { label: 'Pause', severity: 'secondary' },
  go_on: { label: 'Go on working' },
  let_go: { label: 'Let go', severity: 'danger' },
}

/** The step that is on its way to the server. */
const sending = ref(null)
const error = ref('')
const confirming = ref(false)

/** @param {import('@/api/members.js').MemberStep} step */
async function take(step) {
  if (sending.value) return
  sending.value = step
  error.value = ''
  try {
    await takeStep(props.companyId, props.memberId, step)
    await org.load(props.companyId, { force: true })
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = null
    confirming.value = false
  }
}

/** @param {import('@/api/members.js').MemberStep} step */
function choose(step) {
  if (step === 'let_go') confirming.value = true
  else take(step)
}
</script>

<template>
  <section class="supervision">
    <h3>How {{ name }} is doing</h3>
    <p v-if="state">
      {{ state }}
    </p>
    <ul>
      <li
        v-for="fact in facts"
        :key="fact"
      >
        {{ fact }}
      </li>
    </ul>
    <dl
      v-if="results.length"
      class="results"
    >
      <StatTile
        v-for="one in results"
        :key="one.label"
        :label="one.label"
        :value="one.value"
      />
    </dl>
    <small
      v-if="supervision.steps.includes('end_probation')"
      class="muted"
    >
      After the probation your rules decide what {{ name }} may do without asking.
    </small>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div
      v-if="confirming"
      class="confirm"
    >
      <p>
        Let {{ name }} go? {{ name }} stops all work and leaves the team. What {{ name }} has done stays
        in your records. You cannot take this back, but you can hire somebody new.
      </p>
      <div class="buttons">
        <Button
          :label="`Yes, let ${name} go`"
          severity="danger"
          size="small"
          :loading="sending !== null"
          @click="take('let_go')"
        />
        <Button
          label="Back"
          severity="secondary"
          text
          size="small"
          :disabled="sending !== null"
          @click="confirming = false"
        />
      </div>
    </div>
    <div
      v-else-if="supervision.steps.length"
      class="buttons"
    >
      <Button
        v-for="step in supervision.steps"
        :key="step"
        :label="BUTTONS[step].label"
        :severity="BUTTONS[step].severity"
        :outlined="Boolean(BUTTONS[step].severity)"
        size="small"
        :loading="sending === step"
        :disabled="sending !== null"
        @click="choose(step)"
      />
    </div>
    <TrustLevels
      v-if="supervision.trust?.length"
      class="trust"
      :company-id="companyId"
      :member-id="memberId"
      :name="name"
      :trust="supervision.trust"
      :currency="supervision.currency"
      @changed="emit('changed')"
    />
  </section>
</template>

<style scoped>
.supervision,
.confirm {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

ul {
  margin: 0;
  padding-left: 1.25rem;
}

.results {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 2rem;
  margin: 0;
}

.trust {
  margin-top: 0.75rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
