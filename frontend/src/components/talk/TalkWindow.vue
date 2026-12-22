<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { useRouter } from 'vue-router'

import { askToHire } from '@/api/hiring.js'
import { askForWork } from '@/api/tasks.js'
import { askReady, forgetTalk, say, tellHead } from '@/api/talk.js'
import LoadError from '@/components/common/LoadError.vue'
import SidePanel from '@/components/common/SidePanel.vue'
import AllowCard from '@/components/talk/AllowCard.vue'
import TalkInput from '@/components/talk/TalkInput.vue'
import TalkMessage from '@/components/talk/TalkMessage.vue'
import TalkNotes from '@/components/talk/TalkNotes.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { usePolling } from '@/composables/usePolling.js'
import { newRequestId } from '@/lib/forms.js'
import { useStreamStore } from '@/stores/live.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/** The owner asks the head of the company. Nothing is approved or changed by writing here. */

/** Without a stream of changes, ask this often while an answer is awaited. */
const AGAIN = 2000

const session = useSessionStore()
const talk = useTalkStore()
const stream = useStreamStore()
const router = useRouter()
const { openTask } = useOpenTask()

const companyId = computed(() => session.currentCompanyId)
const load = () => talk.load(companyId.value)
watch(companyId, load, { immediate: true })
watch(() => talk.contact, load)
watch(
  () => stream.change,
  (change) => {
    if (!change.what.length || change.what.includes('talk')) load()
  },
)
usePolling(load, () => (!stream.connected && talk.data?.answering ? AGAIN : null))

const head = computed(() => talk.data?.head)
const name = computed(() => head.value?.name ?? 'your CEO')
const title = computed(() => (head.value ? `${head.value.name}, ${head.value.title}` : 'Talk'))
const answering = computed(() => talk.data?.answering)
/** Everybody to talk to; the choice only shows when there is more than one. */
const contacts = computed(() => talk.data?.contacts ?? [])
/** The head's name, while the owner talks to somebody else: a line can be passed on. */
const headName = computed(() => {
  const first = contacts.value[0]
  return talk.contact && first && first.member_id !== talk.contact ? first.name : ''
})
const latest = computed(() => talk.messages.findLast((each) => each.by === 'head')?.id)

const view = ref('talk')
const sending = ref(false)
const working = ref(false)
const problem = ref('')
/** The words for the box "Hire somebody", while it is open. */
const wish = ref(null)
const deleting = ref(false)

const scroll = useTemplateRef('scroll')
watch(
  () => [talk.messages.at(-1)?.id, answering.value?.looked_at.length, view.value],
  async () => {
    await nextTick()
    if (scroll.value) scroll.value.scrollTop = scroll.value.scrollHeight
  },
)

/** @param {() => Promise<unknown>} work */
async function act(work) {
  problem.value = ''
  try {
    await work()
  } catch (e) {
    problem.value = e.message
  }
}

/** One question and its number: trying again after a lost line asks only once. */
let pending = { text: '', requestId: '' }

async function send(text) {
  if (sending.value) return
  sending.value = true
  if (pending.text !== text) pending = { text, requestId: newRequestId() }
  const company = companyId.value
  await act(async () => {
    await say(company, { text, requestId: pending.requestId, memberId: talk.contact })
    pending = { text: '', requestId: '' }
    if (talk.draft.trim() === text) talk.draft = ''
    await load()
  })
  sending.value = false
}

// Something was typed on the Home page: it is sent here, so that the card appears in the talk
watch(
  () => [talk.outbox, talk.data?.can_ask],
  ([text, can]) => {
    if (!text || !can || sending.value) return
    talk.outbox = ''
    send(text)
  },
  { immediate: true },
)

async function ready(key) {
  if (sending.value) return
  sending.value = true
  await act(async () => {
    await askReady(companyId.value, {
      key,
      requestId: newRequestId(),
      memberId: talk.contact,
    })
    await load()
  })
  sending.value = false
}

/** On a phone the window covers the page that a link leads to. */
function follow() {
  if (window.matchMedia?.('(max-width: 47.99rem)').matches) talk.open = false
}

async function start(offer, message) {
  if (offer.kind === 'page') {
    follow()
    router.push(offer.to)
    return
  }
  if (offer.kind === 'hire') {
    // The words the owner just asked with, to correct or to send as they are
    const before = talk.messages.filter((each) => each.seq < message.seq && each.by === 'owner')
    wish.value = before.at(-1)?.text ?? ''
    return
  }
  if (working.value) return
  working.value = true
  await act(async () => {
    const task = await askForWork(companyId.value, {
      memberId: offer.member_id,
      type: offer.type,
    })
    openTask(task.id)
  })
  working.value = false
}

async function hire() {
  if (working.value || wish.value.trim().length < 3) return
  working.value = true
  await act(async () => {
    const task = await askToHire(companyId.value, wish.value.trim())
    wish.value = null
    openTask(task.id)
  })
  working.value = false
}

async function tell(message) {
  await act(async () => {
    await tellHead(companyId.value, message.id)
    problem.value = ''
    told.value = `${headName.value} has it, in the talk with ${headName.value}.`
  })
}

const told = ref('')
watch(() => talk.contact, () => (told.value = ''))

async function forget() {
  await act(async () => {
    await forgetTalk(companyId.value)
    talk.clear()
    deleting.value = false
    await load()
  })
}
</script>

<template>
  <div class="talk-dock">
    <SidePanel
      :title="title"
      @close="talk.open = false"
    >
      <div class="talk">
        <div class="tools">
          <button
            type="button"
            class="link-button"
            :aria-pressed="view === 'notes'"
            @click="view = view === 'notes' ? 'talk' : 'notes'"
          >
            {{ view === 'notes' ? 'Back to the talk' : 'Notes' }}
          </button>
          <template v-if="view === 'talk' && talk.messages.length">
            <button
              v-if="!deleting"
              type="button"
              class="link-button"
              @click="deleting = true"
            >
              Delete this talk
            </button>
            <span
              v-else
              class="sure"
            >
              Really delete it?
              <button
                type="button"
                class="link-button"
                @click="forget"
              >
                Yes, delete
              </button>
              <button
                type="button"
                class="link-button"
                @click="deleting = false"
              >
                No
              </button>
            </span>
          </template>
        </div>

        <div
          v-if="contacts.length > 1"
          class="contacts"
          role="group"
          aria-label="Talk to"
        >
          <Button
            v-for="each in contacts"
            :key="each.member_id"
            type="button"
            :label="each.name"
            size="small"
            :severity="(talk.contact ?? contacts[0].member_id) === each.member_id ? 'primary' : 'secondary'"
            :outlined="(talk.contact ?? contacts[0].member_id) !== each.member_id"
            :aria-pressed="(talk.contact ?? contacts[0].member_id) === each.member_id"
            :title="each.title"
            @click="talk.talkTo(each.member_id === contacts[0].member_id ? null : each.member_id)"
          />
        </div>
        <p
          v-if="told"
          role="status"
          class="muted"
        >
          {{ told }}
        </p>

        <TalkNotes
          v-if="view === 'notes'"
          :company-id="companyId"
        />

        <template v-else>
          <div
            ref="scroll"
            class="scroll"
          >
            <LoadError
              v-if="talk.error"
              :message="talk.error.message"
              @retry="load"
            />
            <AllowCard
              v-if="companyId"
              :company-id="companyId"
            />
            <p
              v-if="talk.data && !talk.messages.length"
              class="muted"
            >
              Ask {{ name }} about your money, stock, customers or work. Nothing is approved or
              changed by what you write here.
            </p>
            <button
              v-if="talk.more"
              type="button"
              class="link-button older"
              @click="act(() => talk.loadOlder(companyId))"
            >
              Show older messages
            </button>
            <ol
              class="messages"
              aria-live="polite"
            >
              <TalkMessage
                v-for="message in talk.messages"
                :key="message.id"
                :company-id="companyId"
                :message="message"
                :is-sample="session.speechAllowed"
                :latest="message.id === latest"
                :busy="working && message.id === latest"
                :tell-name="headName"
                @tell="tell(message)"
                @offer="(offer) => start(offer, message)"
                @follow="follow"
              />
              <li
                v-if="answering"
                class="answering muted"
              >
                {{ name }} {{ answering.looked_at.length ? 'is looking' : 'is reading' }}…
                <span
                  v-for="step in answering.looked_at"
                  :key="step"
                >{{ step }}</span>
              </li>
            </ol>
          </div>

          <div class="bottom">
            <form
              v-if="wish !== null"
              class="hire"
              @submit.prevent="hire"
            >
              <label for="talk-wish">Whom do you need?</label>
              <textarea
                id="talk-wish"
                v-model="wish"
                rows="2"
                maxlength="500"
              />
              <div class="buttons">
                <Button
                  type="submit"
                  :label="`Ask ${name} to hire`"
                  size="small"
                  :loading="working"
                />
                <Button
                  type="button"
                  label="Not now"
                  severity="secondary"
                  text
                  size="small"
                  @click="wish = null"
                />
              </div>
            </form>
            <Message
              v-if="problem"
              severity="warn"
              closable
              @close="problem = ''"
            >
              {{ problem }}
            </Message>
            <p
              v-if="talk.data?.why_not"
              class="muted"
            >
              {{ talk.data.why_not }} The questions below work without it.
            </p>
            <div
              v-if="talk.data"
              class="ready"
              role="group"
              aria-label="Ready questions"
            >
              <button
                v-for="question in talk.data.ready"
                :key="question.key"
                type="button"
                :disabled="sending || Boolean(answering)"
                @click="ready(question.key)"
              >
                {{ question.text }}
              </button>
            </div>
            <TalkInput
              v-model="talk.draft"
              :is-sample="session.speechAllowed"
              :disabled="talk.data?.can_ask === false"
              :busy="sending || Boolean(answering)"
              :placeholder="`Ask ${name}`"
              @send="send"
            />
          </div>
        </template>
      </div>
    </SidePanel>
  </div>
</template>

<style scoped>
.talk-dock {
  position: fixed;
  z-index: 24;
  top: 0;
  right: 0;
  bottom: 0;
  display: flex;
}

/* Inside the dock the panel takes what the dock has */
.talk-dock :deep(.side-panel) {
  position: static;
  width: 26rem;
  flex-basis: 26rem;
  box-shadow: -14px 0 40px rgb(11 42 30 / 15%);
}

.talk-dock :deep(.body) {
  display: flex;
  flex-direction: column;
  padding-bottom: 0.75rem;
}

.talk {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.5rem;
  min-height: 0;
}

.contacts {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.tools {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 0.5rem;
  font-size: 0.875rem;
}

.sure {
  display: flex;
  gap: 0.5rem;
}

.scroll {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.75rem;
  min-height: 6rem;
  overflow: auto;
}

.older {
  align-self: center;
}

.messages {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.answering {
  display: flex;
  flex-direction: column;
  font-size: 0.875rem;
}

.bottom {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.hire {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.hire textarea {
  padding: 0.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
  font: inherit;
}

.ready {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
}

.ready button {
  padding: 0.25rem 0.625rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 999px;
  background: var(--p-content-background);
  color: inherit;
  font: inherit;
  font-size: 0.8125rem;
  cursor: pointer;
}

.ready button:disabled {
  opacity: 0.5;
  cursor: default;
}

@media (max-width: 47.99rem) {
  .talk-dock {
    left: 0;
    /* Above the bar at the bottom, which stays */
    bottom: var(--bottom-bar);
  }

  .talk-dock :deep(.side-panel) {
    width: 100%;
    flex: 1;
    box-shadow: none;
  }
}
</style>
