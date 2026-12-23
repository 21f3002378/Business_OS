<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, useId, watch } from 'vue'

import { getHistory, goBack } from '@/api/definitions.js'

/**
 * The history of one definition (S47-05, S47-10): each version, newest first, who made it,
 * when, what changed in plain words, and on each older version one quiet **Go back to version N**
 * with a confirm. One press makes a new version with N's words; nothing is deleted (D303).
 *
 * Props:
 * - `companyId` (String, required): the company.
 * - `kind` (String, required): 'post', 'workflow', 'steps', 'checklist', 'text' or 'form'.
 * - `itemKey` (String, required): the definition's key ('quote', 'video_hand_in', 'own_1' ...).
 * - `startOpen` (Boolean, default false): shown at once; otherwise a quiet **History** button
 *   opens it, and only then is it asked from the server.
 * - `reloadKey` (Number | String, default 0): change it after a save, and an open history is
 *   asked again.
 * - `canGoBack` (Boolean, default true): false hides every **Go back**.
 *
 * Emits `went-back` with the server's answer `{kind, key, from_version, to_version,
 * new_version}`, after the history is shown again.
 *
 * Slot `actions` (scoped, `{ line }`): more buttons for one version, for example **Use this
 * version** of an own post (S47-09).
 */

const props = defineProps({
  companyId: { type: String, required: true },
  kind: {
    type: String,
    required: true,
    validator: (value) => ['post', 'workflow', 'steps', 'checklist', 'text', 'form'].includes(value),
  },
  itemKey: { type: String, required: true },
  startOpen: { type: Boolean, default: false },
  reloadKey: { type: [Number, String], default: 0 },
  canGoBack: { type: Boolean, default: true },
})

const emit = defineEmits(['went-back'])

const id = useId()
const shown = ref(props.startOpen)
/** @type {import('vue').Ref<import('@/api/definitions.js').HistoryLine[] | null>} */
const lines = ref(null)
const error = ref('')
/** The version whose confirm is open */
const asking = ref(null)
const sending = ref(false)
const problem = ref('')
const note = ref('')

const DAY = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short' })

async function load() {
  error.value = ''
  const asked = `${props.companyId}/${props.kind}/${props.itemKey}`
  try {
    const found = await getHistory(props.companyId, props.kind, props.itemKey)
    if (asked === `${props.companyId}/${props.kind}/${props.itemKey}`) lines.value = found.history
  } catch (e) {
    error.value = e.message
  }
}

watch(
  () => [props.companyId, props.kind, props.itemKey, props.reloadKey, shown.value],
  ([, , , , isShown], before) => {
    // Another definition: what was shown belongs to the old one
    if (before && before.slice(0, 3).join('/') !== [props.companyId, props.kind, props.itemKey].join('/')) {
      lines.value = null
      asking.value = null
      note.value = ''
    }
    if (isShown) load()
  },
  { immediate: true },
)

/** The number the next version gets. */
const nextVersion = computed(() => Math.max(0, ...(lines.value ?? []).map((each) => each.version)) + 1)

/** "Version 3, yours, 23 Dec, by you" */
function heading(line) {
  const parts = [line.label]
  if (line.made_on) parts.push(DAY.format(new Date(line.made_on)))
  if (line.made_by_you) parts.push('by you')
  return parts.join(', ')
}

function examLine(exam) {
  if (!exam || typeof exam.right !== 'number') return ''
  return `Tested with your examples: ${exam.right} of ${exam.tried} right.`
}

function confirmLine(version) {
  const next = nextVersion.value
  if (props.kind === 'post') return `Version ${next} will be a draft with the words of version ${version}.`
  if (props.kind === 'workflow') {
    return `Version ${next} will be the same as version ${version}. Runs started before keep theirs.`
  }
  return `Version ${next} will be the same as version ${version}.`
}

function ask(version) {
  problem.value = ''
  note.value = ''
  asking.value = version
}

async function back(version) {
  if (sending.value) return
  sending.value = true
  problem.value = ''
  try {
    const done = await goBack(props.companyId, props.kind, props.itemKey, version)
    asking.value = null
    note.value = `Version ${done.new_version} is the same as version ${done.to_version}.`
    await load()
    emit('went-back', done)
  } catch (e) {
    problem.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section
    class="history"
    :aria-labelledby="id"
  >
    <h3
      v-if="shown"
      :id="id"
    >
      History
    </h3>
    <Button
      v-else
      :id="id"
      label="History"
      text
      size="small"
      class="open"
      :aria-expanded="false"
      @click="shown = true"
    />

    <template v-if="shown">
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
        <Button
          label="Try again"
          link
          size="small"
          @click="load"
        />
      </Message>
      <p
        v-else-if="!lines"
        class="muted"
      >
        Loading...
      </p>
      <template v-else>
        <p
          v-if="note"
          role="status"
          class="note"
        >
          {{ note }}
        </p>
        <ol class="versions">
          <li
            v-for="line in lines"
            :key="line.version"
            :class="{ 'in-use': line.in_use }"
          >
            <div class="top">
              <strong>{{ heading(line) }}</strong>
              <Tag
                :value="line.state_label"
                :severity="line.in_use ? 'success' : 'secondary'"
              />
            </div>
            <ul
              v-if="line.change.length"
              class="changes"
              data-own-words
            >
              <li
                v-for="(change, number) in line.change"
                :key="number"
              >
                {{ change }}
              </li>
            </ul>
            <p
              v-if="examLine(line.exam)"
              class="muted small"
            >
              {{ examLine(line.exam) }}
            </p>

            <div
              v-if="asking === line.version"
              class="confirm"
            >
              <p>{{ confirmLine(line.version) }}</p>
              <Message
                v-if="problem"
                severity="error"
              >
                {{ problem }}
              </Message>
              <div class="buttons">
                <Button
                  :label="`Yes, go back to version ${line.version}`"
                  size="small"
                  :loading="sending"
                  @click="back(line.version)"
                />
                <Button
                  label="Back"
                  severity="secondary"
                  text
                  size="small"
                  :disabled="sending"
                  @click="asking = null"
                />
              </div>
            </div>
            <div
              v-else
              class="buttons"
            >
              <Button
                v-if="canGoBack && !line.in_use"
                :label="`Go back to version ${line.version}`"
                severity="secondary"
                text
                size="small"
                :disabled="asking !== null && asking !== line.version"
                @click="ask(line.version)"
              />
              <slot
                name="actions"
                :line="line"
              />
            </div>
          </li>
        </ol>
      </template>
    </template>
  </section>
</template>

<style scoped>
.history {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.open {
  align-self: flex-start;
}

.versions {
  margin: 0;
  padding: 0;
  list-style: none;
}

.versions > li {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.625rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}

.versions > li:last-child {
  border-bottom: 0;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.changes {
  margin: 0;
  padding-left: 1.125rem;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.small {
  font-size: 0.8125rem;
}

.confirm {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.75rem;
  border-radius: 8px;
  background: var(--p-surface-100);
}

.buttons:empty {
  display: none;
}

.note {
  color: var(--p-primary-700);
}
</style>
