<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import LoadError from '@/components/common/LoadError.vue'
import OwnPostExam from '@/components/control/own/OwnPostExam.vue'
import OwnPostExamples from '@/components/control/own/OwnPostExamples.vue'
import OwnPostJob from '@/components/control/own/OwnPostJob.vue'
import OwnPostLines from '@/components/control/own/OwnPostLines.vue'
import OwnPostWorks from '@/components/control/own/OwnPostWorks.vue'
import HistoryPanel from '@/components/versions/HistoryPanel.vue'
import { PHONE } from '@/lib/catalogPick.js'
import {
  designOf,
  draftFromDesign,
  emptyDraft,
  exampleReady,
  problemsOf,
  useOwnPostsStore,
} from '@/stores/ownPosts.js'
import { useSessionStore } from '@/stores/session.js'

/**
 * **Make your own post** and the page of one own post (S47-09, D305, D306), at
 * `/control/team/own/:key?` (`?version=N` shows another version). A calm form in four parts:
 * the job, what it does, what it knows, your examples. **Save** is the one main button until the
 * version is saved; then **Test with my examples**. A post that passed is added on probation, and
 * its history can go back. On a phone one part at a time, on a wide screen all of them. No code:
 * a design is made of choices from lists and the owner's words (D122). Owner only.
 */

const session = useSessionStore()
const posts = useOwnPostsStore()
const route = useRoute()
const router = useRouter()

const companyId = computed(() => session.currentCompanyId)
const key = computed(() => String(route.params.key ?? '') || null)
const version = computed(() => {
  const asked = Number(route.query.version)
  return Number.isInteger(asked) && asked > 0 ? asked : null
})

const draft = ref(emptyDraft())
/** The design as it was saved, to know whether the form changed. */
const saved = ref('')
const failed = ref('')
const loading = ref(false)
const saving = ref(false)
const problems = ref([])
const note = ref('')
const reloads = ref(0)

const card = computed(() => (key.value && posts.card?.key === key.value ? posts.card : null))
const form = computed(() => posts.form)
const dirty = computed(() => !card.value || JSON.stringify(designOf(draft.value)) !== saved.value)

function fill(found) {
  draft.value = found ? draftFromDesign(found.design) : emptyDraft()
  saved.value = found ? JSON.stringify(designOf(draft.value)) : ''
}

/** What is shown now, so the page does not load again what it has. */
let shownFor = ''

async function load() {
  const id = companyId.value
  if (!id || !session.isOwner) return
  const wanted = `${id}/${key.value ?? ''}/${version.value ?? ''}`
  if (wanted === shownFor) return
  shownFor = wanted
  failed.value = ''
  problems.value = []
  loading.value = true
  try {
    const asks = [posts.form && posts.companyId === id ? null : posts.loadForm(id)]
    if (key.value) asks.push(posts.open(id, key.value, version.value))
    else posts.close()
    await Promise.all(asks)
    if (posts.error) throw posts.error
    fill(key.value ? posts.card : null)
  } catch (e) {
    shownFor = ''
    failed.value = e.message
  } finally {
    loading.value = false
  }
}

watch([companyId, key, version], load, { immediate: true })

function retry() {
  shownFor = ''
  load()
}

// --- One part at a time on a phone -----------------------------------------------------------

const PARTS = [
  { key: 'job', title: 'The job' },
  { key: 'works', title: 'What it does' },
  { key: 'lines', title: 'What it knows' },
  { key: 'examples', title: 'Your examples' },
]
const phoneQuery = window.matchMedia?.(PHONE)
const phone = ref(Boolean(phoneQuery?.matches))
const followWidth = (event) => (phone.value = event.matches)
phoneQuery?.addEventListener?.('change', followWidth)
onBeforeUnmount(() => phoneQuery?.removeEventListener?.('change', followWidth))

const step = ref(0)
const shownParts = computed(() => (phone.value ? [PARTS[step.value]] : PARTS))
const lastStep = computed(() => !phone.value || step.value === PARTS.length - 1)

async function goTo(number) {
  step.value = Math.max(0, Math.min(PARTS.length - 1, number))
  await nextTick()
  document.getElementById(`part-${PARTS[step.value].key}`)?.focus?.()
}

async function toExamples() {
  if (phone.value) return goTo(PARTS.length - 1)
  await nextTick()
  document.getElementById('part-examples')?.scrollIntoView?.({ behavior: 'smooth' })
}

// --- Save ------------------------------------------------------------------------------------

const readyExamples = computed(
  () => draft.value.examples.filter((example) => exampleReady(example, draft.value.works)).length,
)

async function save() {
  if (saving.value) return
  note.value = ''
  problems.value = problemsOf(draft.value)
  if (problems.value.length) return
  saving.value = true
  try {
    const found = await posts.save(draft.value)
    fill(found)
    note.value = `Saved as version ${found.version}, a draft. Nothing works yet.`
    reloads.value += 1
    shownFor = `${companyId.value}/${found.key}/`
    if (key.value !== found.key || version.value) {
      await router.replace({ name: 'own-post', params: { key: found.key }, query: {} })
    }
  } catch (e) {
    problems.value = [e.message]
  } finally {
    saving.value = false
  }
}

// --- The history -----------------------------------------------------------------------------

function showVersion(number) {
  note.value = ''
  router.push({ query: { ...route.query, version: String(number) } })
}

/** A version that passed its test, which the post may use. */
const usable = (line) =>
  card.value?.member?.kind === 'ai' &&
  !line.in_use &&
  line.exam &&
  line.exam.right === line.exam.tried &&
  !line.exam.dangerous

const using = ref(0)
async function useLine(line) {
  if (using.value) return
  using.value = line.version
  problems.value = []
  try {
    const found = await posts.useVersion(line.version)
    fill(found)
    note.value = `Version ${found.version} is in use now, on probation again.`
    reloads.value += 1
  } catch (e) {
    problems.value = [e.message]
  } finally {
    using.value = 0
  }
}

async function wentBack(done) {
  note.value = `Version ${done.new_version} is a draft with the words of version ${done.to_version}.`
  shownFor = ''
  if (version.value) await router.replace({ query: {} })
  else await load()
}

const versionLine = computed(() => {
  if (!card.value) return ''
  const parts = [`Version ${card.value.version}`]
  if (card.value.in_use_version && card.value.in_use_version !== card.value.version) {
    parts.push(`in use: version ${card.value.in_use_version}`)
  }
  return `${parts.join(', ')}.`
})

const reportsTo = computed(() => (card.value?.member ? card.value.reports_to : null))
</script>

<template>
  <section class="page page-narrow own-post">
    <RouterLink
      :to="{ name: 'team' }"
      class="link-button back"
    >
      Back to the team
    </RouterLink>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="retry"
    />
    <p
      v-else-if="loading && !form"
      class="muted"
    >
      Loading...
    </p>

    <template v-else-if="form">
      <header class="page-header head">
        <div>
          <h1>{{ card ? card.design.title : 'Make your own post' }}</h1>
          <p
            v-if="!card"
            class="muted"
          >
            Made from kinds of work we built and tested. No code. Nothing works before your examples pass.
          </p>
          <p
            v-else
            class="muted"
          >
            {{ versionLine }}
          </p>
        </div>
        <Tag
          v-if="card"
          :value="card.state_label"
          :severity="card.state === 'draft' ? 'secondary' : card.state === 'retired' ? 'contrast' : 'success'"
        />
      </header>

      <p
        v-if="card"
        class="exam-line"
        :class="{ passed: card.passed }"
      >
        {{ card.exam_line }}
      </p>

      <Message
        v-if="card && card.version !== card.newest_version"
        severity="info"
        :closable="false"
      >
        You are looking at version {{ card.version }}. The newest is version {{ card.newest_version }}.
        <Button
          label="Show the newest"
          link
          size="small"
          @click="router.push({ query: {} })"
        />
      </Message>
      <p
        v-else-if="card && card.in_use_version"
        class="muted small"
      >
        A change you save is a new version. The post keeps working with the version in use until you
        use the new one.
      </p>

      <nav
        v-if="phone"
        class="steps"
        aria-label="Parts of the form"
      >
        <p>Part {{ step + 1 }} of {{ PARTS.length }}</p>
        <ol>
          <li
            v-for="(part, number) in PARTS"
            :key="part.key"
          >
            <button
              type="button"
              :aria-current="number === step ? 'step' : undefined"
              :aria-label="part.title"
              @click="goTo(number)"
            />
          </li>
        </ol>
      </nav>

      <section
        v-for="part in shownParts"
        :id="`part-${part.key}`"
        :key="part.key"
        class="panel part"
        :aria-labelledby="`part-${part.key}-title`"
        tabindex="-1"
      >
        <h2 :id="`part-${part.key}-title`">
          {{ part.title }}
        </h2>
        <OwnPostJob
          v-if="part.key === 'job'"
          v-model="draft"
          :form="form"
          :reports-to="reportsTo"
        />
        <OwnPostWorks
          v-else-if="part.key === 'works'"
          v-model="draft"
          :form="form"
          :company-id="companyId"
          @plan-made="posts.addPlan"
        />
        <OwnPostLines
          v-else-if="part.key === 'lines'"
          v-model="draft"
          :form="form"
        />
        <OwnPostExamples
          v-else
          v-model="draft"
          :form="form"
        />
      </section>

      <Message
        v-if="problems.length"
        severity="error"
      >
        <ul class="problems">
          <li
            v-for="problem in problems"
            :key="problem"
          >
            {{ problem }}
          </li>
        </ul>
      </Message>
      <p
        v-if="note"
        class="note"
        role="status"
      >
        {{ note }}
      </p>

      <div
        v-if="!lastStep"
        class="buttons step-buttons"
      >
        <Button
          :label="`Next: ${PARTS[step + 1].title}`"
          @click="goTo(step + 1)"
        />
        <Button
          v-if="step > 0"
          label="Back"
          text
          severity="secondary"
          @click="goTo(step - 1)"
        />
      </div>
      <div
        v-else-if="dirty"
        class="save"
      >
        <div class="buttons">
          <Button
            label="Save"
            :loading="saving"
            @click="save"
          />
          <Button
            v-if="phone && step > 0"
            label="Back"
            text
            severity="secondary"
            @click="goTo(step - 1)"
          />
        </div>
        <p class="muted small">
          Save keeps it as a draft. Nothing works yet. {{ readyExamples }} of {{ form.bounds?.examples_needed ?? 5 }} examples are ready.
        </p>
      </div>

      <section
        v-if="card"
        class="panel part"
      >
        <OwnPostExam
          :card="card"
          :examples="readyExamples"
          :dirty="dirty"
          @change="toExamples"
        />
      </section>

      <section
        v-if="card"
        class="panel part"
      >
        <HistoryPanel
          :company-id="companyId"
          kind="post"
          :item-key="card.key"
          :reload-key="reloads"
          @went-back="wentBack"
        >
          <template #actions="{ line }">
            <Button
              v-if="line.version !== card.version"
              :label="`Show version ${line.version}`"
              text
              size="small"
              severity="secondary"
              @click="showVersion(line.version)"
            />
            <Button
              v-if="usable(line)"
              label="Use this version"
              size="small"
              :loading="using === line.version"
              :disabled="Boolean(using)"
              @click="useLine(line)"
            />
          </template>
        </HistoryPanel>
      </section>
    </template>
  </section>
</template>

<style scoped>
.own-post {
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}

.own-post > * {
  min-width: 0;
  max-width: 100%;
}

.back {
  align-self: flex-start;
}

.head h1 {
  margin: 0;
  overflow-wrap: anywhere;
}

.exam-line {
  font-weight: 600;
}

.exam-line.passed {
  color: var(--p-primary-700);
}

.part {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
  overflow: visible;
}

.part > h2 {
  margin: 0;
}

.part:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.steps {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}

.steps ol {
  display: flex;
  gap: 0.375rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.steps button {
  display: flex;
  align-items: center;
  width: 2.25rem;
  height: 2rem;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: none;
  cursor: pointer;
}

.steps button::after {
  content: '';
  width: 100%;
  height: 0.5rem;
  border-radius: 999px;
  background: var(--p-surface-200);
}

.steps button[aria-current='step']::after {
  background: var(--p-primary-color);
}

.steps button:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}

.save {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.problems {
  margin: 0;
  padding-left: 1.125rem;
}

.note {
  color: var(--p-primary-700);
}

.small {
  font-size: 0.875rem;
}
</style>
