<script setup>
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'

import { retryTask } from '@/api/tasks.js'
import LoadError from '@/components/LoadError.vue'
import { resultViews } from '@/components/results/index.js'
import TaskRuns from '@/components/TaskRuns.vue'
import { usePolling } from '@/composables/usePolling.js'
import { formatMoment } from '@/lib/format.js'
import { pollDelay, taskSentence, taskState } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { useOpenTaskStore } from '@/stores/tasks.js'

const props = defineProps({
  companyId: { type: String, required: true },
  /** The task to show; null keeps the drawer closed. */
  taskId: { type: String, default: null },
})

const emit = defineEmits(['close'])

const open = useOpenTaskStore()
const org = useOrgStore()
const session = useSessionStore()

const showDetails = ref(false)
const trying = ref(false)
const tryError = ref('')

function load() {
  return open.load(props.companyId, props.taskId)
}

watch(
  () => props.taskId,
  (taskId) => {
    showDetails.value = false
    tryError.value = ''
    if (!taskId) return
    load()
    org.load(props.companyId)
  },
  { immediate: true },
)

const task = computed(() => (open.data?.id === props.taskId ? open.data : null))
usePolling(load, () => (task.value ? pollDelay([task.value]) : null))

const who = computed(() => org.nameOf(task.value?.member_id))
const teller = computed(() => org.nameOf(task.value?.contact_id ?? task.value?.member_id))
const state = computed(() => (task.value ? taskState(task.value) : null))
const resultView = computed(() => (task.value?.result ? resultViews[task.value.type] : null))

async function tryAgain() {
  trying.value = true
  tryError.value = ''
  try {
    await retryTask(props.companyId, props.taskId)
  } catch (error) {
    tryError.value = error.message
  }
  // Also after an error: somebody else may have started it already
  await load()
  trying.value = false
}

const visible = computed({
  get: () => props.taskId !== null,
  set: (isOpen) => {
    if (!isOpen) emit('close')
  },
})
</script>

<template>
  <Drawer
    v-model:visible="visible"
    position="right"
    :header="task?.title ?? 'Task'"
    :style="{ width: 'min(40rem, 100vw)' }"
  >
    <LoadError
      v-if="open.error"
      :message="open.error.message"
      @retry="load"
    />
    <p
      v-else-if="!task"
      class="muted"
    >
      Loading the task...
    </p>
    <div
      v-if="task"
      class="task"
    >
      <div class="about">
        <Tag
          :value="state.label"
          :severity="state.severity"
        />
        <span class="muted">
          {{ who }}, {{ formatMoment(task.updated_at) }}.
          {{ task.because ? `Started by: ${task.because}.` : 'Asked for by hand.' }}
        </span>
      </div>

      <component
        :is="resultView"
        v-if="resultView"
        :result="task.result"
      />
      <p
        v-else
        aria-live="polite"
      >
        {{ taskSentence(task, who, teller) }}
      </p>

      <Message
        v-if="tryError"
        severity="error"
      >
        {{ tryError }}
      </Message>
      <div v-if="['needs_help', 'failed'].includes(task.status) && session.isOwner">
        <Button
          label="Try again"
          size="small"
          :loading="trying"
          @click="tryAgain"
        />
      </div>

      <section
        v-if="task.runs.length"
        class="details"
      >
        <button
          type="button"
          class="link-button"
          :aria-expanded="showDetails"
          @click="showDetails = !showDetails"
        >
          {{ showDetails ? 'Hide details' : 'Show details' }}
        </button>
        <TaskRuns
          v-if="showDetails"
          :runs="task.runs"
        />
      </section>
    </div>
  </Drawer>
</template>

<style scoped>
.task {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.about {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.details {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
</style>
