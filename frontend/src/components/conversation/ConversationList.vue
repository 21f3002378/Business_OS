<script setup>
import Button from 'primevue/button'
import { watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { formatMoment } from '@/lib/format.js'
import { useConversationListStore } from '@/stores/conversations.js'

/** The conversations of one room, the newest first. */

const props = defineProps({
  companyId: { type: String, required: true },
  departmentId: { type: String, required: true },
})

const emit = defineEmits(['open'])

const store = useConversationListStore()
const load = () => store.load(props.companyId, { departmentId: props.departmentId })
watch(() => [props.companyId, props.departmentId], load, { immediate: true })
useFollowing(load, () => null)
</script>

<template>
  <div class="conversation-list">
    <LoadError
      v-if="store.error"
      :message="store.error.message"
      @retry="load"
    />
    <p
      v-else-if="!store.items"
      class="muted"
    >
      Loading...
    </p>
    <p
      v-else-if="!store.items.length"
      class="muted"
    >
      Nobody in this room has worked with anybody yet. Work starts by itself, or when you ask your
      CEO.
    </p>
    <ul v-else>
      <li
        v-for="each in store.items"
        :key="each.task_id"
      >
        <button
          type="button"
          @click="emit('open', each.task_id)"
        >
          <b>{{ each.title }}</b>
          <small>{{ formatMoment(each.started_at) }}</small>
          <span>
            {{ each.last_line.hidden ? 'Only the owner sees the last words.' : each.last_line.text }}
          </span>
        </button>
      </li>
    </ul>
    <Button
      v-if="store.nextCursor && !store.error"
      label="Show more"
      severity="secondary"
      outlined
      size="small"
      :loading="store.loading"
      @click="store.loadMore"
    />
  </div>
</template>

<style scoped>
ul {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0 0 0.75rem;
  padding: 0;
  list-style: none;
}

li button {
  display: grid;
  grid-template-columns: 1fr max-content;
  gap: 0.125rem 0.5rem;
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: 0;
  border-radius: 10px;
  background: var(--p-surface-100);
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

li button:hover {
  background: var(--p-primary-50);
}

small {
  color: var(--p-text-muted-color);
}

span {
  grid-column: 1 / -1;
  color: var(--p-text-muted-color);
}
</style>
