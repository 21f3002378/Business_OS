<script setup>
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'

import { dismissTask, retryTask } from '@/api/tasks.js'
import ApprovalCard from '@/components/home/ApprovalCard.vue'
import LoadError from '@/components/common/LoadError.vue'
import { resultViewOf } from '@/components/results/index.js'
import TaskLine from '@/components/home/TaskLine.vue'
import TaskRuns from '@/components/home/TaskRuns.vue'
import JobFeedback from '@/components/home/JobFeedback.vue'
import JobProposal from '@/components/home/JobProposal.vue'
import WorkMark from '@/components/home/WorkMark.vue'
import { useFollowing } from '@/composables/useFollowing.js'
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

const emit = defineEmits(['close', 'open'])

const open = useOpenTaskStore()
const org = useOrgStore()
const session = useSessionStore()

const showDetails = ref(false)
/** 'retry' or 'dismiss' while the server works on it. */
const acting = ref(null)
const actError = ref('')

function load() {
  return open.load(props.companyId, props.taskId)
}

watch(
  () => props.taskId,
  (taskId) => {
    showDetails.value = false
    actError.value = ''
    if (!taskId) return
    load()
    org.load(props.companyId)
  },
  { immediate: true },
)

const task = computed(() => (open.data?.id === props.taskId ? open.data : null))
useFollowing(
  load,
  () => pollDelay([task.value]),
  () => task.value !== null,
)

const who = computed(() => org.nameOf(task.value?.member_id))
const teller = computed(() => org.nameOf(task.value?.contact_id ?? task.value?.member_id))
const state = computed(() => (task.value ? taskState(task.value) : null))
const resultView = computed(() => (task.value?.result ? resultViewOf(task.value.type) : null))

/**
 * @param {'retry' | 'dismiss'} name
 * @param {(companyId: string, taskId: string) => Promise<unknown>} request
 */
async function act(name, request) {
  acting.value = name
  actError.value = ''
  try {
    await request(props.companyId, props.taskId)
  } catch (error) {
    actError.value = error.message
  }
  // Also after an error: somebody else may have done it already
  await load()
  acting.value = null
}

// The X and Escape hide the drawer at once. The address follows, and a slow or cancelled
// navigation must not leave the drawer lying over the page
const hiding = ref(false)
watch(
  () => props.taskId,
  () => (hiding.value = false),
)
const visible = computed({
  get: () => props.taskId !== null && !hiding.value,
  set: (isOpen) => {
    if (isOpen) return
    hiding.value = true
    emit('close')
  },
})
</script>

<template>
  <Drawer
    v-model:visible="visible"
    position="right"
    :header="task?.title ?? 'Task'"
    :close-button-props="{ 'aria-label': 'Close this task' }"
    class="task-window"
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
      <p
        v-if="task.version_line"
        class="version-line"
        data-own-words
      >
        {{ task.version_line }}
      </p>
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

      <ApprovalCard
        v-if="task.approval"
        :key="task.approval.id"
        :company-id="companyId"
        :approval="task.approval"
        @decided="load"
        @open="emit('open', $event)"
      />
      <component
        :is="resultView"
        v-else-if="resultView"
        :result="task.result"
      />
      <p
        v-else
        aria-live="polite"
      >
        {{ taskSentence(task, who, teller, org.nameOf) }}
      </p>

      <Message
        v-if="actError"
        severity="error"
      >
        {{ actError }}
      </Message>
      <div
        v-if="['needs_help', 'failed'].includes(task.status) && session.isOwner"
        class="actions"
      >
        <Button
          label="Try again"
          size="small"
          :loading="acting === 'retry'"
          :disabled="acting !== null"
          @click="act('retry', retryTask)"
        />
        <Button
          v-if="task.status === 'needs_help'"
          label="Dismiss"
          size="small"
          severity="secondary"
          outlined
          :loading="acting === 'dismiss'"
          :disabled="acting !== null"
          @click="act('dismiss', dismissTask)"
        />
        <small class="muted">Dismiss closes this and everything it is a part of.</small>
      </div>

      <WorkMark
        v-if="task.status === 'done' && task.member_id && session.isOwner"
        :key="task.id"
        class="details"
        :company-id="companyId"
        :task="task"
        @marked="load"
      />

      <JobFeedback
        v-if="task.status === 'done' && task.member_id && session.isOwner && !task.type.startsWith('org.')"
        :key="`feedback-${task.id}`"
        class="details"
        :company-id="companyId"
        :task-id="task.id"
      />
      <JobProposal
        v-if="task.type === 'org.job_feedback' && task.status === 'done' && session.isOwner"
        :key="`proposal-${task.id}`"
        class="details"
        :company-id="companyId"
        :task-id="task.id"
        @answered="load"
      />

      <section
        v-if="task.parts?.length"
        class="details"
      >
        <h3>Who does what</h3>
        <ul class="parts">
          <TaskLine
            v-for="part in task.parts"
            :key="part.id"
            :task="part"
            @open="emit('open', $event)"
          />
        </ul>
      </section>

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

/* Which version of the post or the workflow did it (S47-02): small and calm, under the title */
.version-line {
  margin-bottom: -0.75rem;
  color: var(--p-text-muted-color);
  font-size: 0.8125rem;
}

.about {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}

.parts {
  margin: 0;
  padding: 0;
  list-style: none;
}

.details {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding-top: 1rem;
  border-top: 1px solid var(--p-content-border-color);
}
</style>

<style>
/* The window sits outside the page, so its parts are styled here, not in the scoped block */
.task-window .p-drawer-header {
  align-items: flex-start;
}
.task-window .p-drawer-title {
  min-width: 0;
  overflow-wrap: anywhere;
}
/* A long title never pushes the X away, and the X is easy to hit */
.task-window .p-drawer-close-button {
  flex: none;
  width: 2.75rem;
  height: 2.75rem;
}
</style>
