<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref } from 'vue'

import { defaultJobCard, getJobCard, saveJobCard, undoJobCard } from '@/api/members.js'

/** The owner changes what this employee does, in words. The lines set by the app stay. */

const props = defineProps({
  companyId: { type: String, required: true },
  memberId: { type: String, required: true },
})
const emit = defineEmits(['changed'])

/** @type {import('vue').Ref<import('@/api/members.js').JobCard | null>} */
const card = ref(null)
const mission = ref('')
const duties = ref([])
const own = ref([])
const open = ref(false)
const busy = ref(false)
const error = ref('')
const warnings = ref([])

/** @param {import('@/api/members.js').JobCard} found */
function fill(found) {
  card.value = found
  mission.value = found.mission
  duties.value = [...found.duties]
  own.value = [...found.own_limits]
  warnings.value = found.warnings
}

async function run(work) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    fill(await work())
    emit('changed')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function show() {
  error.value = ''
  try {
    fill(await getJobCard(props.companyId, props.memberId))
    open.value = true
  } catch (e) {
    error.value = e.message
  }
}

const save = () =>
  run(() =>
    saveJobCard(props.companyId, props.memberId, {
      mission: mission.value,
      duties: duties.value.filter((line) => line.trim()),
      own_limits: own.value.filter((line) => line.trim()),
    }),
  )
const undo = () => run(() => undoJobCard(props.companyId, props.memberId))
const first = () => run(() => defaultJobCard(props.companyId, props.memberId))
</script>

<template>
  <div class="card-editor">
    <Button
      v-if="!open"
      type="button"
      label="Change the job"
      severity="secondary"
      outlined
      size="small"
      @click="show"
    />
    <Message
      v-if="error && !open"
      severity="error"
    >
      {{ error }}
    </Message>
    <form
      v-if="open && card"
      class="form"
      novalidate
      @submit.prevent="save"
    >
      <label for="job-mission">What I do</label>
      <InputText
        id="job-mission"
        v-model="mission"
        maxlength="300"
        fluid
      />

      <h4>What I am responsible for</h4>
      <div
        v-for="(line, index) in duties"
        :key="index"
        class="line"
      >
        <InputText
          v-model="duties[index]"
          :aria-label="`Duty ${index + 1}`"
          maxlength="300"
          fluid
        />
        <Button
          type="button"
          label="Remove"
          severity="secondary"
          text
          size="small"
          :aria-label="`Remove duty ${index + 1}`"
          @click="duties.splice(index, 1)"
        />
      </div>
      <Button
        type="button"
        label="Add a duty"
        severity="secondary"
        outlined
        size="small"
        @click="duties.push('')"
      />

      <h4>What I do not do</h4>
      <p
        v-for="line in card.locked_limits"
        :key="line"
        class="locked"
      >
        <span aria-hidden="true">🔒</span> {{ line }}
        <small class="muted">Set by the app</small>
      </p>
      <div
        v-for="(line, index) in own"
        :key="`own-${index}`"
        class="line"
      >
        <InputText
          v-model="own[index]"
          :aria-label="`Own limit ${index + 1}`"
          maxlength="300"
          fluid
        />
        <Button
          type="button"
          label="Remove"
          severity="secondary"
          text
          size="small"
          :aria-label="`Remove own limit ${index + 1}`"
          @click="own.splice(index, 1)"
        />
      </div>
      <Button
        type="button"
        label="Add a line"
        severity="secondary"
        outlined
        size="small"
        @click="own.push('')"
      />

      <Message
        v-for="warning in warnings"
        :key="warning"
        severity="warn"
      >
        {{ warning }}
      </Message>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div class="buttons">
        <Button
          type="submit"
          label="Save"
          :loading="busy"
        />
        <Button
          v-if="card.can_undo"
          type="button"
          label="Undo last change"
          severity="secondary"
          outlined
          :disabled="busy"
          @click="undo"
        />
        <Button
          v-if="card.changed_by_owner"
          type="button"
          label="Back to the first job"
          severity="secondary"
          text
          :disabled="busy"
          @click="first"
        />
        <Button
          type="button"
          label="Close"
          severity="secondary"
          text
          @click="open = false"
        />
      </div>
    </form>
  </div>
</template>

<style scoped>
.form {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.line {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}

.locked {
  margin: 0;
}
</style>
