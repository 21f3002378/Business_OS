<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'

import { getOwnPost } from '@/api/ownPosts.js'
import { askForWork, getTask } from '@/api/tasks.js'
import OwnResult from '@/components/results/OwnResult.vue'
import { useOrgStore } from '@/stores/org.js'

/**
 * The desk of an own post (S47-09, D43): "Give it a message" and one main button **Ask {CEO} to
 * give it this**. The work goes through the owner's contact, never straight to the post. The
 * page follows the task, and the reply after a sort, and shows each text with **Copy**: the owner
 * sends it himself (D103). A work that only follows a sort is not offered on its own.
 *
 * Props: `companyId`, `memberId` (the post's member), `postKey` ("own_1"). Emits `open` with a
 * task id, and `asked` after a task was made.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  memberId: { type: String, required: true },
  postKey: { type: String, required: true },
})
const emit = defineEmits(['open', 'asked'])

const org = useOrgStore()
const id = useId()

const WAIT_MS = 2000
const MOST_LOOKS = 90
const LONGEST = 4000

const card = ref(null)
const message = ref('')
const chosen = ref(0)
const sending = ref(false)
const problem = ref('')
/** The task asked for, and the reply that follows a sort. */
const asked = ref(null)
const reply = ref(null)
const late = ref(false)

let gone = false
onBeforeUnmount(() => {
  gone = true
})

async function load() {
  problem.value = ''
  try {
    let found = await getOwnPost(props.companyId, props.postKey)
    if (found.in_use_version && found.in_use_version !== found.version) {
      found = await getOwnPost(props.companyId, props.postKey, found.in_use_version)
    }
    card.value = found
  } catch (e) {
    problem.value = e.message
  }
}
watch(() => `${props.companyId}/${props.postKey}`, load, { immediate: true })

/** Each work that may be asked for, with its task type: "ab.sort.own_1_1". */
const works = computed(() => {
  const design = card.value?.design
  if (!design) return []
  const follows = design.then ? design.then.to : -1
  return design.works
    .map((work, index) => ({
      title: work.title,
      type: `${work.ability}.${props.postKey}_${index + 1}`,
      follows: index === follows,
    }))
    .filter((work) => !work.follows)
})

/** The nearest AI employee above who may be asked: the CEO, or another contact (D43). */
const contact = computed(() => {
  const byId = org.membersById
  let member = byId.get(props.memberId)
  const seen = new Set()
  while (member && !seen.has(member.id)) {
    seen.add(member.id)
    if (member.owner_contact && member.kind === 'ai' && member.id !== props.memberId) return member
    member = member.reports_to_id ? byId.get(member.reports_to_id) : null
  }
  return org.head
})

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const OVER = ['done', 'failed', 'needs_help', 'cancelled']

/** Asks for a task until it is over; null when it takes too long. */
async function follow(taskId, shown) {
  for (let look = 0; look < MOST_LOOKS && !gone; look++) {
    const task = await getTask(props.companyId, taskId)
    shown.value = task
    if (OVER.includes(task.status)) return task
    await sleep(WAIT_MS)
  }
  return null
}

async function ask() {
  const text = message.value.trim()
  const work = works.value[chosen.value]
  if (!text || !work || !contact.value || sending.value) return
  sending.value = true
  problem.value = ''
  asked.value = null
  reply.value = null
  late.value = false
  try {
    const task = await askForWork(props.companyId, {
      memberId: contact.value.id,
      type: work.type,
      text,
    })
    asked.value = task
    message.value = ''
    emit('asked', task)
    const over = await follow(task.id, asked)
    if (!over) {
      late.value = true
      return
    }
    const next = over.result?.then_task_id
    if (next && !gone) {
      if (!(await follow(next, reply))) late.value = true
    }
  } catch (e) {
    problem.value = e.message
  } finally {
    sending.value = false
  }
}

const working = (task) => task && !OVER.includes(task.status)
const stopped = (task) => task && ['failed', 'needs_help', 'cancelled'].includes(task.status)
</script>

<template>
  <section
    class="panel own-ask"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      Give it a message
    </h2>
    <Message
      v-if="problem && !card"
      severity="warn"
      :closable="false"
    >
      {{ problem }}
    </Message>
    <template v-else-if="card">
      <p class="muted small">
        Paste a message you got. {{ contact?.display_name ?? 'The CEO' }} gives it to
        {{ org.nameOf(memberId) }}; nothing is sent to anyone.
      </p>
      <Textarea
        v-model="message"
        :maxlength="LONGEST"
        rows="3"
        auto-resize
        aria-label="The message"
        placeholder="Paste the message here"
        class="wide"
      />
      <small class="muted count">{{ message.length }} / {{ LONGEST }}</small>
      <div
        v-if="works.length > 1"
        class="works"
        role="group"
        aria-label="Which work"
      >
        <Button
          v-for="(work, index) in works"
          :key="work.type"
          :label="`Ask for: ${work.title}`"
          size="small"
          :severity="chosen === index ? 'primary' : 'secondary'"
          :outlined="chosen !== index"
          :aria-pressed="chosen === index"
          @click="chosen = index"
        />
      </div>
      <div class="buttons">
        <Button
          :label="`Ask ${contact?.display_name ?? 'the CEO'} to give it this`"
          :loading="sending"
          :disabled="!message.trim() || !contact || !works.length"
          @click="ask"
        />
      </div>
      <Message
        v-if="problem"
        severity="error"
      >
        {{ problem }}
      </Message>

      <div
        v-for="task in [asked, reply].filter(Boolean)"
        :key="task.id"
        class="result"
        :data-task="task.id"
      >
        <p class="title">
          <strong data-own-words>{{ task.title }}</strong>
        </p>
        <p
          v-if="task.version_line"
          class="muted small"
          data-own-words
        >
          {{ task.version_line }}
        </p>
        <p
          v-if="working(task)"
          class="muted"
          role="status"
        >
          Working on it...
        </p>
        <p
          v-else-if="stopped(task)"
          class="muted"
        >
          {{ task.status_reason || 'It did not finish.' }}
        </p>
        <OwnResult
          v-else-if="task.result"
          :result="task.result"
        />
        <button
          type="button"
          class="link-button"
          @click="emit('open', task.id)"
        >
          Open this piece of work
        </button>
      </div>
      <p
        v-if="late"
        class="muted"
      >
        This takes longer than usual. You find the answer under Work on this desk.
      </p>
    </template>
  </section>
</template>

<style scoped>
.own-ask {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  margin-bottom: 1rem;
  padding: 1rem;
}

.own-ask h2 {
  margin: 0;
  font-size: 1.0625rem;
}

.wide {
  width: 100%;
}

.count {
  align-self: flex-end;
}

.works {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.result {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.75rem;
  border-radius: 8px;
  background: var(--p-surface-50);
  min-width: 0;
}

.small {
  font-size: 0.875rem;
}
</style>
