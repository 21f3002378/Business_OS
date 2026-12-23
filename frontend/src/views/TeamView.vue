<script>
/** What the practice runs found, by company: it stays while this tab is open (S29-13). */
const REMEMBERED_TRIES = new Map()
</script>

<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, onBeforeUnmount, ref, watch } from 'vue'

import { addAiPost, listPosts, markPerson, removePost, tryPost } from '@/api/posts.js'
import { getTask } from '@/api/tasks.js'
import LoadError from '@/components/common/LoadError.vue'
import OwnPostsPart from '@/components/control/own/OwnPostsPart.vue'
import { memberStatusLabel } from '@/lib/labels.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/** The team as posts: every post is held by an AI employee, by a person, or by nobody (D124). */

const session = useSessionStore()
/** @type {import('vue').Ref<import('@/api/posts.js').Post[] | null>} */
const posts = ref(null)
/** What the owner asked for that nobody can do yet (S30-07) */
const wishes = ref([])
const dayOf = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
const error = ref('')
const problem = ref('')
const busy = ref('')
/** The post whose name is being asked, and what the person is called. */
const asking = ref('')
const personName = ref('')
const taking = ref('')

const talk = useTalkStore()
const org = useOrgStore()
/** "On probation" for an AI employee who is still on it: the same words as in the office. */
const stateOf = (post) => {
  if (post.holder !== 'ai') return ''
  const member = (org.graph?.members ?? []).find((each) => each.role_key === post.key)
  return member?.status === 'probation' ? memberStatusLabel('probation') : ''
}
const goal = ref('')
/** The goal goes to the CEO as a sentence. Nothing is added by it. */
function askForTeam() {
  const words = goal.value.trim()
  if (!words) return
  talk.outbox = words
  talk.open = true
  goal.value = ''
}

const search = ref('')
const FILTERS = [
  { key: 'all', label: 'All', fits: () => true },
  { key: 'ai', label: 'AI', fits: (post) => !post.person_only },
  { key: 'people', label: 'People', fits: (post) => post.person_only || post.holder === 'human' },
  { key: 'open', label: 'Not added yet', fits: (post) => !post.holder },
]
const filter = ref('all')
const shown = computed(() => {
  const word = search.value.trim().toLowerCase()
  const fits = FILTERS.find((each) => each.key === filter.value).fits
  // The owner's own posts have their own part above (S47-09)
  return (posts.value ?? []).filter(
    (post) =>
      !post.own && fits(post) && (!word || `${post.title} ${post.does}`.toLowerCase().includes(word)),
  )
})

/** What the practice run of a post found, by post key. A run still going on is not kept. */
const tried = ref(
  Object.fromEntries(
    Object.entries(REMEMBERED_TRIES.get(session.currentCompanyId) ?? {}).filter(
      ([, each]) => !each.running,
    ),
  ),
)
watch(
  tried,
  (now) => {
    if (session.currentCompanyId) REMEMBERED_TRIES.set(session.currentCompanyId, now)
  },
  { deep: true },
)
let gone = false
onBeforeUnmount(() => {
  gone = true
})
const WAIT_MS = 2000
const MOST_LOOKS = 45

async function tryFirst(post) {
  const companyId = session.currentCompanyId
  tried.value = { ...tried.value, [post.key]: { running: true, says: '' } }
  const say = (says) => {
    const at = new Date().toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })
    tried.value = { ...tried.value, [post.key]: { running: false, says, at } }
  }
  try {
    const { task_id: taskId } = await tryPost(companyId, post.key)
    for (let look = 0; look < MOST_LOOKS && !gone; look++) {
      const task = await getTask(companyId, taskId)
      if (task.status === 'done') return say(task.result?.headline ?? '')
      if (['failed', 'needs_help', 'cancelled'].includes(task.status)) {
        return say(task.status_reason || 'The try did not work. Please try again.')
      }
      await new Promise((resolve) => setTimeout(resolve, WAIT_MS))
    }
    say('This takes longer than usual. You find the answer on Home.')
  } catch (e) {
    say(e.message)
  }
}

async function load() {
  try {
    const listed = await listPosts(session.currentCompanyId)
    posts.value = listed.posts
    wishes.value = listed.wishes ?? []
    error.value = ''
    // For the words "On probation"; the page does not wait for it
    org.load(session.currentCompanyId).catch(() => {})
  } catch (e) {
    error.value = e.message
  }
}
watch(() => session.currentCompanyId, (id) => id && load(), { immediate: true })

/**
 * @param {string} key
 * @param {() => Promise<unknown>} job
 */
async function run(key, job) {
  if (busy.value) return
  busy.value = key
  problem.value = ''
  try {
    await job()
    asking.value = ''
    taking.value = ''
    personName.value = ''
    await load()
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = ''
  }
}

const addAi = (post) => run(post.key, () => addAiPost(session.currentCompanyId, post.key))
const takeAway = (post) => run(post.key, () => removePost(session.currentCompanyId, post.key))
const person = (post) =>
  run(post.key, () => markPerson(session.currentCompanyId, post.key, personName.value.trim()))
</script>

<template>
  <section class="page">
    <header>
      <h1>Team</h1>
      <p class="muted">
        Only the CEO is always there. Every other post is yours to add, give to a person who already does
        it, or take away.
      </p>
    </header>
    <form
      class="panel goal"
      @submit.prevent="askForTeam"
    >
      <label for="team-goal">What do you want to build?</label>
      <div class="line">
        <InputText
          id="team-goal"
          v-model="goal"
          maxlength="500"
          placeholder="For example: I want to sell online"
        />
        <Button
          type="submit"
          label="Ask for a team"
          :disabled="!goal.trim()"
        />
      </div>
      <p class="muted">
        Or choose below. Nobody is added before you say so.
      </p>
    </form>
    <OwnPostsPart
      v-if="session.isOwner && session.currentCompanyId"
      :company-id="session.currentCompanyId"
      @changed="load"
    />
    <section
      v-if="wishes.length"
      class="panel wishes"
      aria-label="Wishes nobody can do yet"
    >
      <p>
        You asked for these, and nobody can do them yet:
        {{ wishes.map((each) => `${each.text} (${dayOf(each.on)})`).join(', ') }}.
        Every such wish is noted.
      </p>
    </section>
    <div
      v-if="posts"
      class="find"
    >
      <InputText
        v-model="search"
        aria-label="Search the posts"
        placeholder="Search the posts"
      />
      <div
        class="filters"
        role="group"
        aria-label="Which posts"
      >
        <Button
          v-for="each in FILTERS"
          :key="each.key"
          :label="each.label"
          size="small"
          :severity="filter === each.key ? 'primary' : 'secondary'"
          :aria-pressed="filter === each.key"
          @click="filter = each.key"
        />
      </div>
    </div>
    <p
      v-if="posts && !shown.length"
      class="muted"
    >
      No post fits.
    </p>
    <LoadError
      v-if="error"
      :message="error"
      @retry="load"
    />
    <Message
      v-if="problem"
      severity="warn"
      closable
      @close="problem = ''"
    >
      {{ problem }}
    </Message>
    <ul
      v-if="posts"
      class="plain posts"
    >
      <li
        v-for="post in shown"
        :key="post.key"
        class="panel post"
        :data-post="post.key"
      >
        <div class="head">
          <h2>{{ post.title }}</h2>
          <span
            v-if="post.holder"
            class="muted"
          >
            {{ post.holder === 'ai' ? 'AI employee' : 'A person' }}: {{ post.holder_name }}
          </span>
          <span
            v-if="stateOf(post)"
            class="probation"
          >{{ stateOf(post) }}</span>
          <span
            v-else-if="!post.holder"
            class="muted"
          >Nobody yet</span>
        </div>
        <p>{{ post.does }}</p>
        <details
          v-if="post.may_use?.length || post.works?.length"
          class="more"
        >
          <summary>What it may use, and when it works</summary>
          <ul>
            <li
              v-for="line in [...(post.works ?? []), ...(post.may_use ?? [])]"
              :key="line"
            >
              {{ line }}
            </li>
          </ul>
        </details>
        <p
          v-if="post.tested?.length"
          class="muted tested"
        >
          Tested: {{ post.tested.join('; ') }}.
          {{ post.offered_as_ai === false ? 'For a person until its exam is passed.' : '' }}
        </p>
        <p
          v-if="!post.person_only && !post.holder"
          class="muted price"
        >
          <template v-if="post.credits_a_month">
            About {{ post.credits_a_month }} credits a month, plus what you ask for.
          </template>
          <template v-else>
            Costs only what you ask for.
          </template>
        </p>
        <p
          v-if="tried[post.key]"
          class="tried"
          role="status"
        >
          {{
            tried[post.key].running
              ? 'Trying it on your records. Nothing is saved...'
              : `${tried[post.key].says}${tried[post.key].at ? ` (tried at ${tried[post.key].at})` : ''}`
          }}
        </p>
        <p
          v-if="!post.holder && post.stops_without.length"
          class="muted"
        >
          Waiting for this post: {{ post.stops_without.join(', ') }}.
        </p>
        <p
          v-if="post.must"
          class="muted"
        >
          Always there. You talk to your company through this post.
        </p>
        <div
          v-else-if="!post.holder"
          class="actions"
        >
          <Button
            v-if="!post.person_only"
            :label="`Add ${post.name} as an AI employee`"
            size="small"
            :disabled="Boolean(busy) || post.offered_as_ai === false"
            @click="addAi(post)"
          />
          <Button
            v-if="!post.person_only"
            label="Try it first"
            size="small"
            severity="secondary"
            :disabled="Boolean(busy) || tried[post.key]?.running"
            @click="tryFirst(post)"
          />
          <Button
            :label="post.person_only ? 'Add the person' : 'A person does this'"
            size="small"
            severity="secondary"
            :disabled="Boolean(busy)"
            @click="asking = post.key"
          />
          <form
            v-if="asking === post.key"
            class="ask"
            @submit.prevent="person(post)"
          >
            <label :for="`name-${post.key}`">Who is it?</label>
            <InputText
              :id="`name-${post.key}`"
              v-model="personName"
              maxlength="120"
              placeholder="Name of the person"
            />
            <Button
              type="submit"
              label="Save"
              size="small"
              :disabled="!personName.trim() || Boolean(busy)"
            />
          </form>
        </div>
        <div
          v-else
          class="actions"
        >
          <Button
            v-if="taking !== post.key"
            label="Take away"
            size="small"
            severity="secondary"
            :disabled="Boolean(busy)"
            @click="taking = post.key"
          />
          <template v-else>
            <p>
              Take {{ post.holder_name }} away?
              <span v-if="post.stops_without.length">
                This stops: {{ post.stops_without.join(', ') }}.
              </span>
              Work that is open is cancelled.
            </p>
            <Button
              label="Yes, take away"
              size="small"
              severity="danger"
              :disabled="Boolean(busy)"
              @click="takeAway(post)"
            />
            <Button
              label="No"
              size="small"
              severity="secondary"
              @click="taking = ''"
            />
          </template>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.probation {
  padding: 0.0625rem 0.5rem;
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-size: 0.8125rem;
  font-weight: 600;
}
.posts {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(19rem, 100%), 1fr));
  gap: 1rem;
  align-items: start;
  margin: 0;
  padding: 0;
  list-style: none;
}
.post {
  padding: 0.875rem 1rem;
}
.head h2 {
  font-size: 1.0625rem;
}
.post p {
  margin: 0.375rem 0;
}
.goal {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 1rem;
}
.goal label {
  font-weight: 600;
}
.goal p {
  margin: 0;
}
.line {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
}
.line > input {
  flex: 1;
  min-width: 12rem;
}
.find {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
}
.filters {
  display: flex;
  gap: 0.25rem;
  flex-wrap: wrap;
}
.more summary {
  cursor: pointer;
  color: var(--p-text-muted-color);
}
.more ul {
  margin: 0.5rem 0;
  padding-left: 1.25rem;
}
.price,
.tried {
  margin: 0.25rem 0 0.5rem;
}
.head {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
  align-items: baseline;
}
.head h2 {
  margin: 0;
}
.actions,
.ask {
  display: flex;
  gap: 0.5rem;
  flex-wrap: wrap;
  align-items: center;
}
</style>
