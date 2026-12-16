<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, useId } from 'vue'

import { takeStep } from '@/api/people.js'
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

async function press(step) {
  error.value = ''
  busy.value = true
  try {
    await takeStep(props.companyId, props.work.id, step, note.value.trim() || undefined)
    note.value = ''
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
