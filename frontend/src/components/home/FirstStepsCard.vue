<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, useId, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { chooseStage, getFirstSteps } from '@/api/firstSteps.js'

/** On Home: "3 of 6 done. Next: your prices", or the one question that chooses the list. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const found = ref(null)
const error = ref('')
const busy = ref(false)

async function load() {
  try {
    found.value = await getFirstSteps(props.companyId)
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.companyId, load, { immediate: true })

async function choose(stage) {
  busy.value = true
  try {
    found.value = await chooseStage(props.companyId, stage)
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const done = computed(() => found.value?.steps.filter((step) => step.done).length ?? 0)
const finished = computed(() => found.value?.steps.length && done.value === found.value.steps.length)
</script>

<template>
  <section
    v-if="found?.active"
    class="panel"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      First steps
    </h2>
    <template v-if="!found.stage">
      <p>Do you already sell?</p>
      <div class="buttons">
        <Button
          v-for="(label, key) in found.stages"
          :key="key"
          :label="label"
          size="small"
          :loading="busy"
          @click="choose(key)"
        />
      </div>
    </template>
    <template v-else>
      <p>
        <strong>{{ done }} of {{ found.steps.length }} done.</strong>
        <span v-if="found.next"> Next: {{ found.next.title.toLowerCase() }}</span>
        <span v-else-if="finished"> Everything on the list is done.</span>
      </p>
      <RouterLink :to="{ name: 'first-steps' }">
        Open the list
      </RouterLink>
    </template>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.panel {
  padding: 1rem;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
