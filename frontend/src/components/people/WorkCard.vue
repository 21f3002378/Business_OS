<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, useId } from 'vue'

import { setTicks, takeStep } from '@/api/people.js'
import { formatDay } from '@/lib/format.js'
import { t } from '@/lib/i18n.js'
import { buttonsFor, WORK_STATES } from '@/lib/peopleWork.js'

/** One piece of work for a person, with the steps that this user may take. */

const props = defineProps({
  companyId: { type: String, required: true },
  work: { type: Object, required: true },
  showPerson: { type: Boolean, default: false },
})
const emit = defineEmits(['changed'])

const id = useId()
const note = ref('')
const error = ref('')
const busy = ref(false)
const buttons = computed(() => buttonsFor(props.work.may))
const needsNote = computed(() => buttons.value.some((b) => b.note !== 'none'))
const lastNote = computed(() => props.work.notes.at(-1))
/** A piece of a job: the brief, the details and the person's own list (S32-04) */
const job = computed(() => props.work.job ?? null)
const link = ref('')
const hours = ref('')
const canHandIn = computed(() => props.work.may.includes('hand_in'))
const ticks = ref(Object.fromEntries((props.work.job?.checklist ?? []).map((c) => [c.key, c.ticked])))

async function tick(key, value) {
  error.value = ''
  ticks.value = { ...ticks.value, [key]: value }
  try {
    await setTicks(props.companyId, props.work.id, ticks.value)
  } catch (e) {
    ticks.value = { ...ticks.value, [key]: !value }
    error.value = e.message
  }
}

async function press(step) {
  error.value = ''
  busy.value = true
  try {
    const words = note.value.trim() || undefined
    const spent = step === 'hand_in' && hours.value !== '' ? Number(hours.value) : undefined
    if (step === 'hand_in' && spent !== undefined) {
      await takeStep(props.companyId, props.work.id, step, words, link.value.trim() || undefined, spent)
    } else if (step === 'hand_in' && link.value.trim()) {
      await takeStep(props.companyId, props.work.id, step, words, link.value.trim())
    } else {
      await takeStep(props.companyId, props.work.id, step, words)
    }
    note.value = ''
    link.value = ''
    hours.value = ''
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <li class="work-card">
    <div class="top">
      <strong>{{ work.title }}</strong>
      <span class="muted">{{ WORK_STATES[work.status] ? t(`work.state.${work.status}`) : work.status }}</span>
    </div>
    <p
      v-if="work.due_on"
      class="muted"
    >
      {{ t('work.by', { day: formatDay(work.due_on) }) }}
      <Tag
        v-if="work.late"
        :value="t('work.late')"
        severity="danger"
      />
    </p>
    <p
      v-if="showPerson"
      class="muted"
    >
      {{ work.person_name }}
    </p>
    <p
      v-if="work.by_owner && buttons.some((b) => b.step === 'start' || b.step === 'hand_in')"
      class="muted"
    >
      {{ t('work.no_post') }}
    </p>
    <p
      v-if="lastNote"
      class="note"
    >
      “{{ lastNote.text }}”
    </p>
    <section
      v-if="job"
      class="job"
    >
      <h4>{{ t('work.brief') }}</h4>
      <p class="brief">
        {{ job.brief }}
      </p>
      <dl v-if="job.details.length">
        <template
          v-for="detail in job.details"
          :key="detail.label"
        >
          <dt>{{ detail.label }}</dt>
          <dd>{{ detail.words }}</dd>
        </template>
      </dl>
      <a
        v-if="job.material && /^https?:/i.test(job.material)"
        :href="job.material"
        target="_blank"
        rel="noopener noreferrer"
      >{{ t('work.material') }}</a>
      <ul
        v-if="job.checklist.length"
        class="checks"
      >
        <li
          v-for="point in job.checklist"
          :key="point.key"
        >
          <label>
            <input
              type="checkbox"
              :checked="ticks[point.key]"
              :disabled="!['given', 'started', 'sent_back'].includes(work.status)"
              @change="tick(point.key, $event.target.checked)"
            >
            {{ point.text }}
          </label>
        </li>
      </ul>
      <template v-if="canHandIn">
        <label :for="`${id}-link`">{{ t('work.link_label') }}</label>
        <input
          :id="`${id}-link`"
          v-model="link"
          type="url"
          inputmode="url"
          maxlength="500"
          autocomplete="off"
          placeholder="https://"
        >
        <label :for="`${id}-hours`">{{ t('work.hours_label') }}</label>
        <input
          :id="`${id}-hours`"
          v-model="hours"
          type="number"
          inputmode="decimal"
          min="0.25"
          max="200"
          step="0.25"
          placeholder="2.5"
        >
      </template>
    </section>
    <template v-if="buttons.length">
      <label
        v-if="needsNote"
        :for="`${id}-note`"
        class="muted"
      >{{ t('work.note_label') }}</label>
      <input
        v-if="needsNote"
        :id="`${id}-note`"
        v-model="note"
        maxlength="1000"
        autocomplete="off"
      >
      <div class="buttons">
        <Button
          v-for="button in buttons"
          :key="button.step"
          :label="t(`work.step.${button.step}`)"
          size="small"
          :severity="button.step === 'accept' || button.step === 'start' || button.step === 'hand_in' ? undefined : 'secondary'"
          :loading="busy"
          @click="press(button.step)"
        />
      </div>
    </template>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </li>
</template>

<style scoped>
.work-card {
  list-style: none;
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--p-content-border-color, #e5e7eb);
  display: grid;
  gap: 0.375rem;
}
.top {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
}
.job {
  display: grid;
  gap: 0.5rem;
}
.job h4,
.job p,
.job dl {
  margin: 0;
}
.brief {
  white-space: pre-line;
}
.checks {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 0.5rem;
}
.checks label {
  display: flex;
  gap: 0.5rem;
  align-items: flex-start;
  min-height: 2.5rem;
}
.job dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.25rem 0.75rem;
}
.job dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.note {
  margin: 0;
  font-style: italic;
}
.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
