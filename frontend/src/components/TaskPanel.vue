<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'

import LoadError from '@/components/LoadError.vue'
import TaskLine from '@/components/TaskLine.vue'

defineProps({
  title: { type: String, required: true },
  /** What to say when there are no tasks. */
  emptyText: { type: String, required: true },
  /** One of the lists in stores/tasks.js. */
  list: { type: Object, required: true },
})

const emit = defineEmits(['open', 'retry'])
</script>

<template>
  <Card class="task-panel">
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
      <ul v-if="list.items?.length">
        <slot
          v-for="task in list.items"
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
      <Button
        v-if="list.nextCursor && !list.error"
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
.task-panel {
  height: 100%;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
</style>
