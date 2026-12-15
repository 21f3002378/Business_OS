<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import {
  addContact,
  getFirstSteps,
  hideFirstSteps,
  sayFirstSteps,
  startedFirstSteps,
} from '@/api/firstSteps.js'
import { useSessionStore } from '@/stores/session.js'

/** The list of first steps. Each step is marked done by itself when the records show it. */

const session = useSessionStore()
const router = useRouter()
const found = ref(null)
const error = ref('')
const busy = ref(false)
const needs = ref('')
const stops = ref('')
const person = ref('')

async function load() {
  try {
    found.value = await getFirstSteps(session.currentCompanyId)
    needs.value = found.value.needs
    stops.value = found.value.stops
  } catch (e) {
    error.value = e.message
  }
}
watch(() => session.currentCompanyId, load, { immediate: true })

async function run(job) {
  busy.value = true
  error.value = ''
  try {
    await job()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const save = () =>
  run(() => sayFirstSteps(session.currentCompanyId, { needs: needs.value, stops: stops.value }))
const add = (kind) =>
  run(async () => {
    await addContact(session.currentCompanyId, { kind, name: person.value })
    person.value = ''
  })
const started = () => run(() => startedFirstSteps(session.currentCompanyId))
async function hide() {
  await hideFirstSteps(session.currentCompanyId)
  router.push({ name: 'home' })
}
</script>

<template>
  <section class="page page-narrow">
    <header>
      <h1>First steps</h1>
      <p class="muted">
        A step is ticked by itself when the app sees it in your records.
      </p>
    </header>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <p v-if="found && !found.active">
      There is no list for this company.
    </p>
    <ol v-if="found?.active">
      <li
        v-for="step in found.steps"
        :key="step.key"
      >
        <strong>{{ step.done ? '✓' : '○' }} {{ step.title }}</strong>
        <p class="muted">
          {{ step.help }}
        </p>
        <RouterLink
          v-if="step.page !== 'first-steps'"
          :to="{ name: step.page }"
        >
          Go there
        </RouterLink>
      </li>
    </ol>
    <section v-if="found?.active && found.stage">
      <h2>Add a person</h2>
      <div class="row">
        <label for="fs-person">Name</label>
        <input
          id="fs-person"
          v-model="person"
          maxlength="120"
          autocomplete="off"
        >
        <Button
          :label="found.stage === 'start' ? 'Could buy' : 'Customer'"
          size="small"
          :disabled="busy || !person.trim()"
          @click="add('customer')"
        />
        <Button
          label="Seller"
          size="small"
          severity="secondary"
          :disabled="busy || !person.trim()"
          @click="add('supplier')"
        />
      </div>
    </section>
    <section v-if="found?.active && found.stage === 'start'">
      <h2>In your own words</h2>
      <div class="field">
        <label for="fs-needs">What do you need to begin?</label>
        <textarea
          id="fs-needs"
          v-model="needs"
          rows="3"
          maxlength="1000"
        />
      </div>
      <div class="field">
        <label for="fs-stops">What stops you today?</label>
        <textarea
          id="fs-stops"
          v-model="stops"
          rows="3"
          maxlength="1000"
        />
      </div>
      <Button
        label="Save"
        size="small"
        :loading="busy"
        @click="save"
      />
      <p v-if="!found.started">
        Until you have started, only the morning brief runs by itself.
      </p>
      <Button
        v-if="!found.started"
        label="I have started"
        size="small"
        severity="secondary"
        :disabled="busy"
        @click="started"
      />
    </section>
    <Button
      v-if="found?.active"
      label="Hide this list"
      size="small"
      severity="secondary"
      @click="hide"
    />
  </section>
</template>

<style scoped>
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}
</style>
