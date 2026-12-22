<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { createFromPlan, describeAgain, goOnByHand, sendAnswers } from '@/api/builder.js'
import DescribeForm from '@/components/builder/DescribeForm.vue'
import ProposalForm from '@/components/builder/ProposalForm.vue'
import QuestionsForm from '@/components/builder/QuestionsForm.vue'
import ThrowAway from '@/components/builder/ThrowAway.vue'
import LoadError from '@/components/common/LoadError.vue'
import { usePolling } from '@/composables/usePolling.js'
import { usePlanStore } from '@/stores/builder.js'
import { useSessionStore } from '@/stores/session.js'

/** From the description to the company: it is read, questions, the proposal, created. */

const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const store = usePlanStore()

const companyId = computed(() => String(route.params.companyId))
const plan = computed(() => store.data)
const load = () => store.load(companyId.value)

/** The owner looks at an earlier step again. @type {import('vue').Ref<'text' | 'questions' | null>} */
const back = ref(null)
const sending = ref(false)
const error = ref('')

watch(
  companyId,
  () => {
    back.value = null
    error.value = ''
    // The route is left while the company is created
    if (route.name === 'plan') load()
  },
  { immediate: true },
)

const READING = 1_500
const WAITING = 5_000
usePolling(load, () => {
  if (plan.value?.state === 'reading') return READING
  return plan.value?.state === 'waiting' ? WAITING : null
})

const step = computed(() => {
  if (!plan.value || plan.value.state === 'created') return null
  return back.value ?? (plan.value.state === 'unclear' ? 'text' : plan.value.state)
})
const TITLES = {
  text: 'Your business',
  reading: 'Your business',
  waiting: 'Your business',
  questions: 'A few questions',
  proposal: 'This is your company',
}

async function showCompany() {
  session.selectCompany(companyId.value)
  // Created in another tab: this one does not know it yet
  if (!session.memberships.some((m) => m.company_id === companyId.value)) await session.load()
  router.replace({ name: 'office' })
}
watch(
  () => plan.value?.state,
  (state) => {
    if (state === 'created' && !sending.value) showCompany()
  },
  { immediate: true },
)

/**
 * One change at a time; a double click arrives before the button is drawn as busy.
 * @param {() => Promise<any>} change
 */
async function send(change) {
  if (sending.value) return
  sending.value = true
  error.value = ''
  try {
    await change()
    window.scrollTo({ top: 0 })
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

/** @param {Promise<import('@/api/builder.js').Plan>} request */
async function goOn(request) {
  const changed = await request
  if (changed.company_id !== companyId.value) return
  store.data = changed
  back.value = null
}

const describe = ({ text }) => send(() => goOn(describeAgain(companyId.value, text)))
const byHand = () => send(() => goOn(goOnByHand(companyId.value)))
const answer = (answers, forget) =>
  send(async () => {
    await goOn(sendAnswers(companyId.value, answers))
    forget()
  })
const create = (chosen, forget) =>
  send(async () => {
    const company = await createFromPlan(companyId.value, chosen)
    forget()
    session.addCompany(company)
    await router.replace({ name: 'office' })
  })
</script>

<template>
  <section class="page plan">
    <LoadError
      v-if="store.error && !plan"
      :message="store.error.message"
      @retry="load"
    />
    <p
      v-else-if="!step"
      class="muted"
    >
      Loading...
    </p>
    <template v-else>
      <header>
        <h1>{{ TITLES[step] }}</h1>
        <p
          v-if="step === 'proposal'"
          class="muted"
        >
          Change what does not fit. Nothing is created before you press the button at the end.
        </p>
      </header>

      <template v-if="step === 'text'">
        <Message
          v-if="plan.state === 'unclear'"
          severity="info"
        >
          {{ plan.head_name }} could not see from this what your business does. Please write a little
          more: what do you sell, make or do, and for whom?
        </Message>
        <DescribeForm
          :text="plan.description"
          :ask-for-sample="false"
          :sample="plan.is_sample"
          :sending="sending"
          :error="error"
          @send="describe"
        >
          <Button
            v-if="plan.state === 'unclear'"
            label="Tick boxes instead"
            severity="secondary"
            text
            :disabled="sending"
            @click="byHand"
          />
          <Button
            v-else
            label="Back"
            severity="secondary"
            text
            :disabled="sending"
            @click="back = null"
          />
        </DescribeForm>
      </template>

      <template v-else-if="step === 'reading' || step === 'waiting'">
        <blockquote>{{ plan.description || 'You tick the boxes' }}</blockquote>
        <div
          v-if="step === 'reading'"
          role="status"
          class="section"
        >
          <p>{{ plan.head_name }} is reading this. It usually takes a few seconds.</p>
          <ProgressBar
            mode="indeterminate"
            aria-label="Reading"
            class="bar"
          />
        </div>
        <Message
          v-else
          severity="warn"
        >
          {{ plan.head_name }} cannot read this right now. {{ plan.problem }}
          You can go on without the AI: tick a few boxes instead.
        </Message>
        <Message
          v-if="error"
          severity="error"
        >
          {{ error }}
        </Message>
        <div class="buttons">
          <Button
            :label="step === 'waiting' ? 'Go on without the AI' : 'Tick boxes instead'"
            :severity="step === 'waiting' ? undefined : 'secondary'"
            :text="step === 'reading'"
            :loading="sending"
            @click="byHand"
          />
          <Button
            v-if="step === 'waiting'"
            label="Try again now"
            severity="secondary"
            outlined
            :disabled="sending"
            @click="describe({ text: plan.description })"
          />
        </div>
      </template>

      <QuestionsForm
        v-else-if="step === 'questions'"
        :key="`${companyId}-${plan.by_hand}`"
        :plan="plan"
        :sending="sending"
        :error="error"
        @answered="answer"
      >
        <Button
          v-if="back"
          label="Back"
          severity="secondary"
          text
          :disabled="sending"
          @click="back = null"
        />
        <Button
          v-else
          label="Change my text"
          severity="secondary"
          text
          :disabled="sending"
          @click="back = 'text'"
        />
      </QuestionsForm>

      <ProposalForm
        v-else
        :key="companyId"
        :plan="plan"
        :sending="sending"
        :error="error"
        @create="create"
      >
        <Button
          v-if="plan.questions.length"
          label="Change my answers"
          severity="secondary"
          text
          :disabled="sending"
          @click="back = 'questions'"
        />
        <Button
          label="Change my text"
          severity="secondary"
          text
          :disabled="sending"
          @click="back = 'text'"
        />
      </ProposalForm>

      <ThrowAway
        :company-id="companyId"
        @gone="router.replace({ name: 'new-company' })"
      />
    </template>
  </section>
</template>

<style scoped>
.plan {
  max-width: 44rem;
}

blockquote {
  margin: 0;
  padding: 0.75rem 1rem;
  border-left: 3px solid var(--p-content-border-color);
  color: var(--p-text-muted-color);
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.bar {
  height: 4px;
}
</style>
