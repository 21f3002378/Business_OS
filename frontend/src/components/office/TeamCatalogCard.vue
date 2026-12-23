<script setup>
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import Message from 'primevue/message'
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'

import { firstWeekOf, setUpTeam, teamCard } from '@/api/teams.js'
import { onPhone } from '@/lib/catalogPick.js'
import { useOrgStore } from '@/stores/org.js'

/**
 * A team of the catalog as HR's card (S45-07, S45-10): what it does, its posts with ticks, what
 * runs by itself after this, what it needs, and about how many credits a month. Code made every
 * word of it. Nothing is added before "Add these"; pressing it twice sets the team up once.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** The team to show; null: the card is closed. */
  teamKey: { type: String, default: null },
  /** Where it was put in the office: { kind: 'room', id, name } or { kind: 'floor' }. */
  target: { type: Object, default: null },
  /** A proposal of the weekly look that this card answers (S45-06). */
  proposalId: { type: String, default: null },
})
const emit = defineEmits(['close', 'added'])

const POLL_MS = 2000
const MOST_WAIT_MS = 120000

const id = useId()
const org = useOrgStore()

const card = ref(null)
const loading = ref(false)
const problem = ref('')
const rows = ref([])
const saving = ref(false)
const done = ref(null)
const firstWeek = ref(null)
const stillWriting = ref(false)

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

async function load() {
  problem.value = ''
  loading.value = true
  try {
    card.value = await teamCard(props.companyId, props.teamKey)
    rows.value = card.value.rows.map((row) => ({
      ...row,
      canBeAi: !row.person_only && row.offered_as_ai,
      waitsForExam: !row.person_only && !row.offered_as_ai,
    }))
  } catch (error) {
    problem.value = error.message
  } finally {
    loading.value = false
  }
}

watch(
  () => props.teamKey,
  (key) => {
    stop()
    card.value = null
    done.value = null
    firstWeek.value = null
    stillWriting.value = false
    if (key) load()
  },
  { immediate: true },
)

const visible = computed({
  get: () => Boolean(props.teamKey),
  set: (open) => {
    if (!open) emit('close')
  },
})
const position = computed(() => (onPhone() ? 'bottom' : 'center'))

const ticked = computed(() => rows.value.filter((row) => row.ticked))
const rules = computed(() => card.value?.rules.filter((rule) => rule.label) ?? [])
const missing = computed(() => card.value?.needs.filter((need) => !need.met) ?? [])
/** Why "Add these" waits: the first need that is missing. */
const blocked = computed(() =>
  card.value && !card.value.needs_met
    ? card.value.missing_need || 'Something it needs is missing.'
    : '',
)
// A team that is not set up needs at least one post; one that is may still lack a workflow
const nothingTicked = computed(() => !ticked.value.length && !card.value?.set_up)

/** Where the team works: its department is fixed by code (D60), not by the room it was put on. */
const roomNote = computed(() => {
  if (!card.value) return ''
  const room = (org.graph?.departments ?? []).find(({ key }) => key === card.value.team.department)
  if (!room) return 'This team gets a room of its own when you add it.'
  const dropped = props.target?.kind === 'room' ? props.target : null
  if (dropped && dropped.id !== room.id) return `Posts of this team work in ${room.name}.`
  return `Goes into the ${room.name} room.`
})

/** What the setup did, in the card's own titles. */
const addedTitles = computed(() => {
  const titles = new Map(card.value?.rows.map((row) => [row.key, row.title]) ?? [])
  return (done.value?.posts ?? []).map((key) => titles.get(key) ?? key)
})
const switchedOn = computed(() => {
  const titles = new Map(card.value?.workflows.map((each) => [each.key, each.title]) ?? [])
  return (done.value?.workflows ?? []).map((key) => titles.get(key) ?? key)
})
const firstWeekLines = computed(() =>
  (firstWeek.value?.text ?? '')
    .split(/\n+|(?<=[.!?।])\s+/)
    .map((line) => line.trim())
    .filter(Boolean),
)

async function lookAtList(since) {
  try {
    firstWeek.value = await firstWeekOf(props.companyId, props.teamKey)
  } catch {
    firstWeek.value = null
    return
  }
  if (firstWeek.value.state !== 'writing') return
  if (Date.now() - since > MOST_WAIT_MS) {
    stillWriting.value = true
    return
  }
  timer = setTimeout(() => lookAtList(since), POLL_MS)
}

async function addThese() {
  if (saving.value || done.value || nothingTicked.value || blocked.value) return
  saving.value = true
  problem.value = ''
  try {
    done.value = await setUpTeam(props.companyId, props.teamKey, {
      group_id: card.value.group_id,
      rows: ticked.value.map((row) => ({ key: row.key, kind: row.kind, name: '' })),
      ...(props.proposalId ? { proposal_id: props.proposalId } : {}),
    })
    org.load(props.companyId, { force: true })
    emit('added', props.teamKey)
    lookAtList(Date.now())
  } catch (error) {
    problem.value = error.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :position="position"
    :header="card?.team.title ?? 'Team'"
    :close-button-props="{ 'aria-label': 'Close the team card' }"
    class="catalog-card"
    :style="{ width: 'min(34rem, 100vw)' }"
  >
    <p
      v-if="loading && !card"
      class="muted"
    >
      Loading the team...
    </p>
    <template v-else-if="card">
      <p class="about">
        {{ card.team.about }}
      </p>
      <p class="muted room-note">
        {{ roomNote }}
      </p>

      <section
        v-if="done"
        class="done"
        role="status"
      >
        <h3>Set up.</h3>
        <p v-if="addedTitles.length">
          Added: {{ addedTitles.join(', ') }}.
        </p>
        <p v-if="switchedOn.length">
          Now on: {{ switchedOn.join(', ') }}.
        </p>
        <p
          v-if="firstWeek?.state === 'writing' && !stillWriting"
          class="muted"
        >
          {{ firstWeek.says || 'Pooja is writing the first-week list.' }}
        </p>
        <p
          v-else-if="stillWriting"
          class="muted"
        >
          The first-week list is still being written. Look again in a minute.
        </p>
        <template v-else-if="firstWeekLines.length">
          <h4>The first week</h4>
          <ul class="first-week">
            <li
              v-for="(line, at) in firstWeekLines"
              :key="at"
            >
              {{ line }}
            </li>
          </ul>
        </template>
      </section>

      <template v-else>
        <div class="credits">
          <b>{{ card.credits_a_month }}</b>
          <span>credits a month, about</span>
          <small class="muted">Plus the work you ask for.</small>
        </div>

        <section :aria-labelledby="`${id}-posts`">
          <h3 :id="`${id}-posts`">
            Its posts
          </h3>
          <ul class="rows">
            <li
              v-for="(row, at) in rows"
              :key="row.key"
              class="row"
            >
              <label class="pick">
                <input
                  v-model="row.ticked"
                  type="checkbox"
                >
                <span>
                  <strong>{{ row.title }}</strong>
                  <span
                    class="badge"
                    :class="{ person: row.kind === 'person' }"
                  >{{ row.kind === 'ai' ? 'AI' : 'Person' }}</span>
                </span>
              </label>
              <p
                v-if="row.does"
                class="muted"
              >
                {{ row.does }}
              </p>
              <p
                v-if="row.tested.length && row.kind === 'ai'"
                class="muted"
              >
                {{ row.tested[0] }}
              </p>
              <p
                v-if="row.waitsForExam"
                class="muted"
              >
                For a person until its exam is passed.
              </p>
              <div
                v-if="row.ticked && row.canBeAi"
                class="kind"
              >
                <label :for="`${id}-kind-${at}`">Who does it</label>
                <select
                  :id="`${id}-kind-${at}`"
                  v-model="row.kind"
                >
                  <option value="ai">
                    AI employee
                  </option>
                  <option value="person">
                    A person
                  </option>
                </select>
              </div>
            </li>
            <li
              v-for="post in card.held"
              :key="post.key"
              class="row held muted"
            >
              {{ post.title }}: already here{{ post.holder_name ? ` (${post.holder_name})` : '' }}.
            </li>
          </ul>
          <p
            v-if="!rows.length"
            class="muted"
          >
            Everybody of this team is here already.
          </p>
        </section>

        <section v-if="card.workflows.length || rules.length">
          <h3>Runs by itself after this</h3>
          <ul class="plain">
            <li
              v-for="workflow in card.workflows"
              :key="workflow.key"
            >
              <strong>{{ workflow.title }}</strong>
              <span class="muted">{{ workflow.says }}</span>
            </li>
            <li
              v-for="rule in rules"
              :key="rule.key"
            >
              <strong>{{ rule.label }}</strong>
              <span :class="rule.off_by_owner ? 'warn' : 'muted'">{{ rule.says }}</span>
            </li>
          </ul>
        </section>

        <section v-if="card.needs.length">
          <h3>Needs</h3>
          <ul
            v-if="missing.length"
            :id="`${id}-missing`"
            class="plain"
          >
            <li
              v-for="need in missing"
              :key="`${need.kind}:${need.key}`"
              class="missing"
            >
              {{ need.reason }}
            </li>
          </ul>
          <p
            v-else
            class="muted"
          >
            Everything it needs is there.
          </p>
        </section>

        <p
          v-if="card.by"
          class="muted small"
        >
          {{ `Made by ${card.by}, HR, from the catalog.` }}
        </p>
        <div class="buttons">
          <Button
            label="Add these"
            :disabled="nothingTicked || Boolean(blocked)"
            :aria-describedby="blocked ? `${id}-missing` : undefined"
            :loading="saving"
            @click="addThese"
          />
        </div>
      </template>
    </template>
    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>
  </Dialog>
</template>

<style scoped>
.about {
  margin: 0;
  font-size: 1.05rem;
  line-height: 1.5;
}

.room-note {
  margin: 0.25rem 0 1rem;
}

h3 {
  margin: 1rem 0 0.5rem;
  font-size: 0.95rem;
}

h4 {
  margin: 0.75rem 0 0.25rem;
  font-size: 0.9rem;
}

.credits {
  display: grid;
  gap: 0.1rem;
  padding: 0.875rem 1rem;
  border-radius: 12px;
  background: var(--p-surface-50);
}

.credits b {
  font-size: 2rem;
  line-height: 1.1;
}

.rows,
.plain,
.first-week {
  display: grid;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.plain li {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  align-items: baseline;
}

.first-week {
  padding-left: 1.1rem;
  list-style: disc;
}

.row {
  display: grid;
  gap: 0.25rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--p-surface-200);
}

.row p {
  margin: 0;
  font-size: 0.875rem;
}

.pick {
  display: flex;
  gap: 0.5rem;
  align-items: baseline;
  min-height: 2rem;
}

.badge {
  margin-left: 0.5rem;
  padding: 0.05rem 0.45rem;
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-size: 0.75rem;
  font-weight: 600;
}

.badge.person {
  background: var(--p-surface-100);
  color: var(--p-text-muted-color);
}

.kind {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}

.warn,
.missing {
  color: var(--p-amber-700);
}

.buttons {
  display: flex;
  margin-top: 1rem;
}

.buttons :deep(.p-button) {
  flex: 1;
}

.small {
  margin: 0.75rem 0 0;
  font-size: 0.85rem;
}

.done h3 {
  margin-top: 0;
  font-size: 1.25rem;
}
</style>
