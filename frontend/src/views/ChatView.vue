<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { computed, nextTick, ref, watch } from 'vue'

import { getMessages, giveWork, listRooms, markRead, sendMessage } from '@/api/chat.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { merged, statusWords, threadsOf } from '@/lib/chat.js'
import { useSessionStore } from '@/stores/session.js'
import { useStreamStore } from '@/stores/live.js'

/** The company works in one chat: rooms with people and AI employees. The owner reads all. */

const session = useSessionStore()
const stream = useStreamStore()
const { openTask } = useOpenTask()

const rooms = ref([])
const roomId = ref(null)
const messages = ref([])
const people = ref([])
const answering = ref([])
const error = ref('')
const text = ref('')
/** The room whose line is on its way: only that room waits (review 3) */
const sendingIn = ref(null)
const sending = computed(() => sendingIn.value !== null && sendingIn.value === roomId.value)
const sendError = ref('')
const givingId = ref(null)
const title = ref('')
/** On a phone the list of rooms and the room take turns. */
const inRoom = ref(false)
const log = ref(null)

const room = computed(() => rooms.value.find((each) => each.id === roomId.value) ?? null)
const threads = computed(() => threadsOf(messages.value))
const lastSeq = computed(() => messages.value.at(-1)?.seq ?? 0)
const giving = computed(() => people.value.find((each) => each.id === givingId.value) ?? null)
const givable = computed(() => people.value.filter((each) => each.requests.length || each.may_give))

async function loadRooms() {
  try {
    rooms.value = (await listRooms(session.currentCompanyId)).rooms
    error.value = ''
    if (!roomId.value && rooms.value.length) roomId.value = rooms.value[0].id
  } catch (e) {
    error.value = e.message
  }
}

async function loadRoom({ fresh = false } = {}) {
  if (!roomId.value) return
  try {
    const page = await getMessages(
      session.currentCompanyId,
      roomId.value,
      fresh ? 0 : lastSeq.value,
    )
    messages.value = fresh ? page.messages : merged(messages.value, page.messages)
    people.value = page.people
    answering.value = page.answering ?? []
    error.value = ''
    await nextTick()
    if (log.value) log.value.scrollTop = log.value.scrollHeight
    if (lastSeq.value) {
      await markRead(session.currentCompanyId, roomId.value, lastSeq.value)
      const here = rooms.value.find((each) => each.id === roomId.value)
      if (here) here.unread = 0
    }
  } catch (e) {
    error.value = e.message
  }
}

watch(() => session.currentCompanyId, loadRooms, { immediate: true })
watch(roomId, () => {
  messages.value = []
  givingId.value = null
  loadRoom({ fresh: true })
})
// A new message arrives without reloading
watch(
  () => stream.change,
  (change) => {
    if (!change || !(change.what.length === 0 || change.what.includes('chat'))) return
    loadRooms()
    loadRoom()
  },
)

function open(id) {
  roomId.value = id
  inRoom.value = true
}

async function send() {
  const words = text.value.trim()
  if (!words || sending.value) return
  const here = roomId.value
  sendingIn.value = here
  try {
    sendError.value = ''
    await sendMessage(session.currentCompanyId, here, words)
    // The owner may have gone to another room and begun a new line there
    if (roomId.value === here && text.value.trim() === words) text.value = ''
    if (roomId.value === here) await loadRoom()
  } catch (e) {
    // Next to the box, where the eyes are; the words stay in it
    if (roomId.value === here) sendError.value = e.message
  } finally {
    if (sendingIn.value === here) sendingIn.value = null
  }
}

async function give(body) {
  try {
    await giveWork(session.currentCompanyId, roomId.value, body)
    givingId.value = null
    title.value = ''
    await loadRoom()
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <section class="chat page">
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div
      class="chat-layout"
      :class="{ 'in-room': inRoom }"
    >
      <nav
        class="rooms"
        aria-label="Rooms"
      >
        <button
          v-for="each in rooms"
          :key="each.id"
          type="button"
          class="room"
          :class="{ here: each.id === roomId }"
          @click="open(each.id)"
        >
          <!-- The company's own room carries its name: kept as written (review 3) -->
          <span :data-own-words="each.kind === 'company' ? '' : null">{{ each.title }}</span>
          <Tag
            v-if="each.unread"
            :value="String(each.unread)"
            severity="info"
          />
        </button>
      </nav>

      <div
        v-if="room"
        class="room-window"
      >
        <header>
          <Button
            class="back"
            label="Rooms"
            text
            @click="inRoom = false"
          />
          <h1 :data-own-words="room.kind === 'company' ? '' : null">
            {{ room.title }}
          </h1>
          <p class="muted">
            The owner can read this room.
          </p>
          <p
            v-if="answering.length"
            class="muted"
          >
            Who answers here:
            {{ answering.map((each) => `@${each.name} (${each.title})`).join(', ') }}. The others get
            work with the buttons.
          </p>
        </header>

        <ol
          ref="log"
          class="log"
        >
          <li
            v-for="line in threads"
            :key="line.message.id"
            :class="['line', line.message.kind, { mine: line.message.mine }]"
          >
            <span class="who">{{ line.message.by_name ?? (line.message.mine ? 'You' : '') }}</span>
            <span
              class="words"
              :data-own-words="line.message.mine || null"
            >{{ line.message.text }}</span>
            <Tag
              v-if="line.message.kind === 'work' && line.message.status"
              :value="statusWords(line.message.status)"
            />
            <template v-if="line.message.kind === 'card'">
              <button
                v-if="line.message.task_id"
                type="button"
                class="look"
                @click="openTask(line.message.task_id)"
              >
                Look at it
              </button>
              <router-link
                v-else
                :to="{ name: 'home' }"
              >
                Look at it
              </router-link>
            </template>
            <ol
              v-if="line.replies.length"
              class="thread"
            >
              <li
                v-for="reply in line.replies"
                :key="reply.id"
                class="line"
              >
                <span class="who">{{ reply.by_name ?? (reply.mine ? 'You' : '') }}</span>
                <span class="words">{{ reply.text }}</span>
              </li>
            </ol>
          </li>
        </ol>

        <section
          v-if="givable.length"
          class="give"
        >
          <label>
            <span class="muted">Give work to</span>
            <select
              v-model="givingId"
              aria-label="Give work to"
            >
              <option :value="null">Choose…</option>
              <option
                v-for="each in givable"
                :key="each.id"
                :value="each.id"
              >
                {{ each.name }} ({{ each.title }})
              </option>
            </select>
          </label>
          <div
            v-if="giving && giving.ai"
            class="buttons"
          >
            <Button
              v-for="each in giving.requests"
              :key="each.type"
              :label="each.title"
              size="small"
              severity="secondary"
              @click="give({ member_id: giving.id, type: each.type })"
            />
          </div>
          <form
            v-else-if="giving"
            class="buttons"
            @submit.prevent="give({ member_id: giving.id, title })"
          >
            <InputText
              v-model="title"
              placeholder="What is the work?"
              aria-label="What is the work?"
              maxlength="200"
            />
            <Button
              type="submit"
              label="Give work"
              size="small"
              :disabled="!title.trim()"
            />
          </form>
        </section>

        <form
          class="composer"
          @submit.prevent="send"
        >
          <Textarea
            v-model="text"
            rows="2"
            auto-resize
            placeholder="Write to the room"
            aria-label="Write to the room"
            maxlength="2000"
          />
          <Button
            type="submit"
            label="Send"
            :disabled="!text.trim() || sending"
          />
          <Message
            v-if="sendError"
            class="send-error"
            severity="error"
            role="alert"
          >
            {{ sendError }} Your words are still here. Press Send to try again.
          </Message>
        </form>
      </div>
      <p
        v-else
        class="muted"
      >
        No rooms yet.
      </p>
    </div>
  </section>
</template>

<style scoped>
.look {
  padding: 0;
  border: 0;
  background: none;
  font: inherit;
  color: var(--p-primary-color);
  text-decoration: underline;
  cursor: pointer;
}

.chat-layout {
  display: grid;
  grid-template-columns: 14rem 1fr;
  gap: 1.25rem;
  min-height: 60vh;
}
.rooms {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.room {
  font: inherit;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.6rem 0.75rem;
  border: 0;
  border-radius: 0.5rem;
  background: transparent;
  text-align: left;
  cursor: pointer;
}
.room.here {
  background: var(--p-surface-100, #f1f1f1);
  font-weight: 600;
}
.room-window {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.log {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  max-height: 50vh;
  overflow-y: auto;
}
.line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 0.6rem;
  align-items: baseline;
}
.who {
  font-weight: 600;
}
.line.card .words {
  font-style: italic;
}
.thread {
  list-style: none;
  flex-basis: 100%;
  margin: 0.25rem 0 0 1.25rem;
  padding: 0 0 0 0.75rem;
  border-left: 2px solid var(--p-surface-200, #e5e5e5);
}
.give {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.give label {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
.composer {
  display: flex;
  gap: 0.5rem;
  align-items: flex-end;
}
.composer :deep(textarea) {
  flex: 1;
}
.back {
  display: none;
}
@media (max-width: 640px) {
  .chat-layout {
    grid-template-columns: 1fr;
  }
  .chat-layout:not(.in-room) .room-window {
    display: none;
  }
  .chat-layout.in-room .rooms {
    display: none;
  }
  .back {
    display: inline-flex;
  }
}
</style>
