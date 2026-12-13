<script setup>
import Tag from 'primevue/tag'
import { computed } from 'vue'

import { formatMoment } from '@/lib/format.js'
import { taskSentence, taskState } from '@/lib/tasks.js'
import { useOrgStore } from '@/stores/org.js'

const props = defineProps({
  task: {
    type: /** @type {import('vue').PropType<import('@/api/tasks.js').Task>} */ (Object),
    required: true,
  },
})

const emit = defineEmits(['open'])

const org = useOrgStore()

const who = computed(() => org.nameOf(props.task.member_id))
const teller = computed(() => org.nameOf(props.task.contact_id ?? props.task.member_id))
const state = computed(() => taskState(props.task))
</script>

<template>
  <li class="task-line">
    <div class="task-text">
      <button
        type="button"
        class="link-button"
        @click="emit('open', task.id)"
      >
        {{ task.title }}
      </button>
      <p>{{ taskSentence(task, who, teller, org.nameOf) }}</p>
      <small class="muted">{{ who }}, {{ formatMoment(task.updated_at) }}</small>
    </div>
    <Tag
      :value="state.label"
      :severity="state.severity"
      class="task-state"
    />
  </li>
</template>

<style scoped>
.task-line {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.task-line:first-child {
  border-top: 0;
}

.task-text {
  min-width: 0;
  overflow-wrap: anywhere;
}

.task-state {
  flex-shrink: 0;
  font-size: 0.75rem;
}
</style>
