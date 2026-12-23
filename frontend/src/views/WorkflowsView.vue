<script setup>
import Button from 'primevue/button'
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import LoadError from '@/components/common/LoadError.vue'
import WorkflowEditor from '@/components/control/WorkflowEditor.vue'
import HistoryPanel from '@/components/versions/HistoryPanel.vue'
import { useWorkflowsStore } from '@/stores/definitions.js'
import { useSessionStore } from '@/stores/session.js'

/**
 * **Control → Workflows** (S47-10, D302): what runs in this company, each workflow in plain words
 * with the version in use. **Make your own version** changes only what its file allows; every
 * save is a version, runs started before keep theirs, and the history can go back. Owner only.
 * `?open=<key>` shows one workflow with its editor.
 */

const session = useSessionStore()
const workflows = useWorkflowsStore()
const route = useRoute()
const router = useRouter()

const companyId = computed(() => session.currentCompanyId)

watch(
  companyId,
  (id) => {
    if (id && session.isOwner) workflows.load(id)
  },
  { immediate: true },
)

const openKey = computed(() => String(route.query.open ?? '') || null)
const opened = computed(() => (openKey.value ? workflows.cardOf(openKey.value) : null))
const shown = computed(() =>
  opened.value ? [opened.value] : (workflows.cards ?? []),
)

const editing = ref(false)
const note = ref('')
/** Changed after a save or a go-back, so the history is asked again */
const reloads = ref(0)

/** Opened from a list card's **Make your own version**: the editor shows at once */
let editNext = false
watch(openKey, () => {
  editing.value = editNext
  editNext = false
  note.value = ''
})

function open(key) {
  editNext = true
  router.push({ query: { ...route.query, open: key } })
}

/** Something in it may be changed: a setting, a step to switch off, or one more wait. */
const changeable = (card) =>
  card.settings.length > 0 ||
  card.switchable.length > 0 ||
  card.steps.some((step) =>
    card.steps.some(
      (other) =>
        other.key !== step.key &&
        other.number <= step.number &&
        !step.fixed_after.includes(other.key),
    ),
  )

function all() {
  router.push({ query: { ...route.query, open: undefined } })
}

function saved({ version }) {
  editing.value = false
  note.value = `Saved as version ${version}. Work started before keeps its version.`
  reloads.value += 1
}

async function wentBack() {
  note.value = ''
  await workflows.reload()
}

const settingText = (setting) =>
  setting.unit_label ? `${setting.value} ${setting.unit_label}` : String(setting.value)

const retry = () => workflows.load(companyId.value)
</script>

<template>
  <section class="page page-narrow">
    <header class="page-header">
      <div>
        <h1>Workflows</h1>
        <p class="muted">
          How work runs in this company, step by step. Make your own version: work that already
          started keeps the version it started with.
        </p>
      </div>
    </header>

    <LoadError
      v-if="workflows.error && !workflows.cards"
      :message="workflows.error.message"
      @retry="retry"
    />
    <p
      v-else-if="!workflows.cards"
      class="muted"
    >
      Loading...
    </p>
    <p
      v-else-if="!workflows.cards.length"
      class="muted"
    >
      No workflows yet. They come with the posts that do the work.
    </p>
    <template v-else>
      <Button
        v-if="openKey"
        label="All workflows"
        text
        size="small"
        class="back"
        @click="all"
      />
      <p
        v-if="openKey && !opened"
        class="muted"
      >
        We could not find that workflow.
      </p>

      <article
        v-for="card in shown"
        :key="card.key"
        class="panel card"
        :aria-labelledby="`wf-${card.key}`"
      >
        <header class="top">
          <h2 :id="`wf-${card.key}`">
            {{ card.title }}
          </h2>
          <Tag
            :value="card.label"
            :severity="card.as_it_came ? 'secondary' : 'success'"
          />
        </header>
        <p
          v-if="!card.enabled"
          class="muted small"
        >
          Waits until somebody holds every post it needs.
        </p>

        <p class="muted small">
          Starts: {{ card.starts_when.join(' · ') }}
        </p>

        <ol
          class="steps"
          data-own-words
        >
          <li
            v-for="step in card.steps"
            :key="step.key"
            :class="{ off: step.off }"
          >
            {{ step.line }}
          </li>
          <li>{{ card.lead }}</li>
        </ol>

        <dl
          v-if="card.settings.length"
          class="settings"
        >
          <div
            v-for="setting in card.settings"
            :key="setting.key"
          >
            <dt>{{ setting.label }}</dt>
            <dd>{{ settingText(setting) }}</dd>
          </div>
        </dl>

        <p
          v-if="opened && note"
          role="status"
          class="note"
        >
          {{ note }}
        </p>

        <WorkflowEditor
          v-if="opened && editing"
          :card="card"
          @saved="saved"
          @cancel="editing = false"
        />
        <p
          v-else-if="!changeable(card)"
          class="muted small"
        >
          Nothing in this workflow can be changed.
        </p>
        <div
          v-else
          class="buttons"
        >
          <Button
            v-if="opened"
            label="Make your own version"
            @click="editing = true"
          />
          <Button
            v-else
            label="Make your own version"
            severity="secondary"
            outlined
            size="small"
            @click="open(card.key)"
          />
        </div>
        <Button
          v-if="!opened"
          label="History"
          text
          size="small"
          class="back"
          @click="router.push({ query: { ...route.query, open: card.key } })"
        />

        <HistoryPanel
          v-if="opened"
          :company-id="companyId"
          kind="workflow"
          :item-key="card.key"
          :reload-key="reloads"
          start-open
          @went-back="wentBack"
        />
      </article>
    </template>
  </section>
</template>

<style scoped>
.card {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
  padding: 1.25rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.steps {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.steps li.off {
  color: var(--p-text-muted-color);
  text-decoration: line-through;
}

.settings {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem 2rem;
  margin: 0;
}

.settings dt {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.settings dd {
  margin: 0;
  font-size: 1.75rem;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.back {
  align-self: flex-start;
}

.note {
  color: var(--p-primary-700);
}

.small {
  font-size: 0.875rem;
}
</style>
