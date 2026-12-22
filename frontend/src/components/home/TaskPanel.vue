<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import { computed } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import TaskLine from '@/components/home/TaskLine.vue'

const props = defineProps({
  title: { type: String, required: true },
  /** What to say when there are no tasks. */
  emptyText: { type: String, required: true },
  /** One of the lists in stores/tasks.js. */
  list: { type: Object, required: true },
  /** Without tasks: one line instead of a box. */
  short: { type: Boolean, default: false },
  /** Show at most this many; 0: all that are loaded. */
  most: { type: Number, default: 0 },
})

const emit = defineEmits(['open', 'retry'])

const shown = computed(() =>
  props.most ? (props.list.items ?? []).slice(0, props.most) : (props.list.items ?? []),
)
const calm = computed(() => props.short && !props.list.error && props.list.items?.length === 0)
</script>

<template>
  <p
    v-if="calm"
    class="task-calm muted"
  >
    <strong>{{ title }}:</strong> {{ emptyText }}
  </p>
  <Card
    v-else
    class="task-panel"
  >
    <template #title>
      <h2>{{ title }}</h2>
    </template>
    <template #content>
      <LoadError
        v-if="list.error"
        :message="list.error.message"
        @retry="emit('retry')"
      />
      <p
        v-else-if="!list.items"
        class="muted"
      >
        Loading...
      </p>
      <p
        v-else-if="!list.items.length"
        class="muted"
      >
        {{ emptyText }}
      </p>
      <ul v-if="shown.length">
        <slot
          v-for="task in shown"
          :key="task.id"
          name="task"
          :task="task"
        >
          <TaskLine
            :task="task"
            @open="emit('open', $event)"
          />
        </slot>
      </ul>
      <slot name="more" />
      <Button
        v-if="!most && list.nextCursor && !list.error"
        label="Show more"
        severity="secondary"
        outlined
        size="small"
        :loading="list.loading"
        @click="list.loadMore"
      />
    </template>
  </Card>
</template>

<style scoped>
.task-calm {
  padding: 0.25rem 0.25rem;
}

.task-panel {
  height: 100%;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
</style>
