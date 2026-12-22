<script setup>
import { computed, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { formatMoment } from '@/lib/format.js'
import { useConversationStore } from '@/stores/conversations.js'
import { useOrgStore } from '@/stores/org.js'

/** A piece of work as a talk: who asked whom, what they answered, what you said. */

const props = defineProps({
  companyId: { type: String, required: true },
  taskId: { type: String, required: true },
})

const store = useConversationStore()
const org = useOrgStore()
const { openTask } = useOpenTask()

const load = () => store.load(props.companyId, props.taskId)
watch(() => [props.companyId, props.taskId], load, { immediate: true })
const ongoing = computed(
  () => store.data && !['done', 'cancelled', 'failed'].includes(store.data.status),
)
useFollowing(load, () => (ongoing.value ? 3_000 : null))

/** Lines that are nobody's words: they stand in the middle. */
const NOTES = ['started', 'closed', 'stopped']

const lines = computed(() =>
  (store.data?.lines ?? []).map((line) => ({
    ...line,
    note: NOTES.includes(line.kind),
    // The owner's own side is at the right, like in any chat
    mine: line.kind === 'owner',
    speaker: line.from_id ? org.nameOf(line.from_id) : 'You',
    listener: line.to_id ? org.nameOf(line.to_id) : 'you',
  })),
)
</script>

<template>
  <div class="conversation">
    <p class="about muted">
      The answers are word for word. The questions are fixed sentences of the app.
    </p>
    <LoadError
      v-if="store.error"
      :message="store.error.message"
      @retry="load"
    />
    <p
      v-else-if="!store.data"
      class="muted"
    >
      Loading...
    </p>
    <p
      v-else-if="!lines.length"
      class="muted"
    >
      Nothing has been said about this yet.
    </p>
    <ol
      v-else
      aria-live="polite"
    >
      <li
        v-for="line in lines"
        :key="line.key"
        :class="[`is-${line.kind}`, { note: line.note, mine: line.mine }]"
      >
        <template v-if="line.note">
          <span class="bubble">
            {{ line.hidden ? 'Only the owner sees this.' : line.text }}
          </span>
          <small>{{ formatMoment(line.at) }}</small>
        </template>
        <template v-else>
          <small>
            {{ line.speaker }} to {{ line.listener }}
            <time>{{ formatMoment(line.at) }}</time>
          </small>
          <span
            class="bubble"
            :class="{ hidden: line.hidden }"
          >
            {{ line.hidden ? 'Only the owner sees this.' : line.text }}
          </span>
        </template>
      </li>
    </ol>
    <button
      v-if="store.data"
      type="button"
      class="link-button"
      @click="openTask(store.data.task_id)"
    >
      Open this piece of work
    </button>
  </div>
</template>

<style scoped>
.conversation {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.about {
  padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--p-content-border-color);
  font-size: 0.875rem;
}

ol {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  max-width: 92%;
}

li.mine {
  align-self: flex-end;
  align-items: flex-end;
}

li.note {
  align-self: center;
  align-items: center;
  max-width: 100%;
  text-align: center;
}

small {
  margin: 0 0.25rem 2px;
  color: var(--p-text-muted-color);
}

time {
  margin-left: 0.25rem;
}

.bubble {
  padding: 0.5rem 0.875rem;
  border-radius: 15px 15px 15px 4px;
  background: var(--p-surface-100);
  overflow-wrap: anywhere;
}

.mine .bubble {
  border-radius: 15px 15px 4px 15px;
  background: var(--p-primary-700);
  color: #fff;
}

.note .bubble {
  padding: 0.25rem 0.875rem;
  border-radius: 13px;
  background: var(--p-primary-50);
  color: var(--p-primary-900);
  font-size: 0.875rem;
}

.is-asked_owner .bubble {
  background: var(--p-amber-100);
}

.is-done .bubble {
  background: var(--p-primary-100);
  font-weight: 600;
}

.bubble.hidden {
  color: var(--p-text-muted-color);
  font-style: italic;
}

.link-button {
  align-self: flex-start;
}
</style>
