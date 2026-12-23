<script setup>
import Button from 'primevue/button'
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import { getDesk, getProfile } from '@/api/members.js'
import { listTasks } from '@/api/tasks.js'
import LoadError from '@/components/common/LoadError.vue'
import MemberKindTag from '@/components/common/MemberKindTag.vue'
import OwnPostAsk from '@/components/control/own/OwnPostAsk.vue'
import TaskLine from '@/components/home/TaskLine.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import PeopleOpenWork from '@/components/people/PeopleOpenWork.vue'
import { formatMoment, plural } from '@/lib/format.js'
import { memberStatusLabel } from '@/lib/labels.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/**
 * One employee's desk: its work, what it was given and reported, what it passed on, and its
 * job. Every line comes from a saved record.
 */

const route = useRoute()
const session = useSessionStore()
const org = useOrgStore()
const talk = useTalkStore()
const { openTask } = useOpenTask()

const desk = ref(null)
const profile = ref(null)
const failed = ref('')
const part = ref('work')
const search = ref('')
const tasks = ref([])
const cursor = ref(null)
const memberId = computed(() => String(route.params.memberId ?? ''))
/** The owner's own post this employee holds, if any: its desk takes a message (S47-09). */
const ownKey = computed(() => {
  const key = org.membersById.get(memberId.value)?.role_key ?? ''
  return key.startsWith('own_') ? key : null
})

const OPEN = (task) => !['done', 'cancelled', 'failed'].includes(task.status)
const open = computed(() => tasks.value.filter(OPEN))
const finished = computed(() => tasks.value.filter((task) => !OPEN(task)))

const parts = computed(() => [
  { key: 'work', label: 'Work' },
  { key: 'up', label: desk.value?.boss ? `With ${desk.value.boss}` : 'With you' },
  { key: 'down', label: 'With the team' },
  { key: 'job', label: 'Job' },
  ...(session.isOwner ? [{ key: 'trace', label: 'What the AI did' }] : []),
])

const KINDS = {
  given: 'Got the work',
  reported: 'Reported',
  stuck: 'Got stuck',
  asked: 'Asked you',
  passed: 'Passed on',
  answered: 'Answered',
}

let asked = 0
async function loadTasks(more = false) {
  const number = ++asked
  const page = await listTasks(session.currentCompanyId, {
    memberId: memberId.value,
    q: search.value.trim() || null,
    cursor: more ? cursor.value : null,
  })
  if (number !== asked) return
  tasks.value = more ? [...tasks.value, ...page.items] : page.items
  cursor.value = page.nextCursor
}

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId || !memberId.value) return
  failed.value = ''
  desk.value = null
  try {
    const [found, job] = await Promise.all([
      getDesk(companyId, memberId.value),
      getProfile(companyId, memberId.value),
      loadTasks(),
    ])
    desk.value = found
    profile.value = job
    org.load(companyId)
  } catch (e) {
    failed.value = e.message
  }
}
watch([() => session.currentCompanyId, memberId], load, { immediate: true })

function find() {
  loadTasks().catch((e) => {
    failed.value = e.message
  })
}
function more() {
  loadTasks(true).catch((e) => {
    failed.value = e.message
  })
}

function talkTo() {
  talk.talkTo(desk.value.member_id)
  talk.open = true
}
</script>

<template>
  <section class="page page-narrow desk">
    <RouterLink
      :to="{ name: 'office' }"
      class="link-button back"
    >
      Back to the office
    </RouterLink>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="!desk"
      class="muted"
    >
      Loading the desk...
    </p>
    <template v-else>
      <header class="panel head">
        <h1>{{ desk.name }}</h1>
        <p class="who">
          <span>{{ desk.title }}</span>
          <MemberKindTag :kind="desk.kind" />
          <span class="muted">{{ memberStatusLabel(desk.status) }}</span>
        </p>
        <p class="muted">
          {{ [desk.department, desk.boss && `Reports to ${desk.boss}`].filter(Boolean).join(' · ') }}
        </p>
        <p
          v-if="desk.use"
          class="muted"
        >
          {{ desk.use.credits_on ? `This month: ${desk.use.credits} credits` : `This month: ${plural(desk.use.calls, 'AI call')}` }}
        </p>
        <Button
          v-if="session.isOwner && desk.kind === 'ai' && desk.owner_contact"
          :label="`Talk to ${desk.name}`"
          size="small"
          @click="talkTo"
        />
        <RouterLink
          v-else-if="session.isOwner"
          :to="{ name: 'office', query: { member: desk.member_id } }"
          class="link-button"
        >
          Give work
        </RouterLink>
      </header>

      <div
        class="tabs"
        role="group"
        aria-label="Parts of the desk"
      >
        <button
          v-for="each in parts"
          :key="each.key"
          type="button"
          :aria-pressed="part === each.key"
          @click="part = each.key"
        >
          {{ each.label }}
        </button>
      </div>

      <div
        v-if="part === 'work'"
        data-part="work"
      >
        <OwnPostAsk
          v-if="session.isOwner && desk.kind === 'ai' && ownKey"
          :key="`${desk.member_id}/${ownKey}`"
          :company-id="session.currentCompanyId"
          :member-id="desk.member_id"
          :post-key="ownKey"
          @open="openTask"
          @asked="find"
        />
        <PeopleOpenWork
          v-if="desk.kind === 'human'"
          :key="desk.member_id"
          :company-id="session.currentCompanyId"
          :member-id="desk.member_id"
        />
        <form
          class="search"
          @submit.prevent="find"
        >
          <input
            v-model="search"
            type="search"
            aria-label="Search the work"
            placeholder="Search the work"
            maxlength="100"
          >
          <Button
            type="submit"
            label="Search"
            size="small"
            severity="secondary"
          />
        </form>
        <h2>Open now</h2>
        <p
          v-if="!open.length"
          class="muted"
        >
          Nothing is open.
        </p>
        <ul class="list">
          <TaskLine
            v-for="task in open"
            :key="task.id"
            :task="task"
            @open="openTask"
          />
        </ul>
        <h2>Finished</h2>
        <p
          v-if="!finished.length"
          class="muted"
        >
          Nothing is finished yet.
        </p>
        <ul class="list">
          <TaskLine
            v-for="task in finished"
            :key="task.id"
            :task="task"
            @open="openTask"
          />
        </ul>
        <Button
          v-if="cursor"
          label="Show more"
          size="small"
          severity="secondary"
          @click="more"
        />
      </div>

      <div
        v-else-if="part === 'up' || part === 'down'"
        :data-part="part"
      >
        <p
          v-if="!desk[part].length"
          class="muted"
        >
          {{
            part === 'up'
              ? 'Nothing was given or reported yet.'
              : 'Nothing passed on yet. When work is split, the parts and their answers show here.'
          }}
        </p>
        <ul class="lines">
          <li
            v-for="(line, at) in desk[part]"
            :key="`${line.task_id}-${line.kind}-${at}`"
            class="panel"
          >
            <p class="meta muted">
              <span>{{ KINDS[line.kind] ?? line.kind }}</span>
              <span v-if="line.who">{{ line.who }}</span>
              <span>{{ formatMoment(line.at) }}</span>
            </p>
            <p data-own-words>
              {{ line.text }}
            </p>
            <button
              type="button"
              class="link-button"
              @click="openTask(line.task_id)"
            >
              Open this piece of work
            </button>
          </li>
        </ul>
      </div>

      <div
        v-else-if="part === 'job'"
        class="job"
        data-part="job"
      >
        <p v-if="desk.kind !== 'ai'">
          {{ desk.name }} is a person, so BusinessOS does not do this work.
        </p>
        <template v-else-if="profile">
          <template
            v-for="list in [
              { title: 'What I do', lines: profile.responsibilities },
              { title: 'What I may do', lines: profile.may_use },
              { title: 'What I do not do', lines: profile.out_of_scope },
              { title: 'What no AI employee may ever do here', lines: org.graph?.limits ?? [] },
            ]"
            :key="list.title"
          >
            <section v-if="list.lines?.length">
              <h2>{{ list.title }}</h2>
              <ul>
                <li
                  v-for="line in list.lines"
                  :key="line"
                >
                  {{ line }}
                </li>
              </ul>
            </section>
          </template>
          <RouterLink
            v-if="session.isOwner"
            :to="{ name: 'office', query: { member: desk.member_id } }"
            class="link-button"
          >
            Change the job
          </RouterLink>
        </template>
      </div>

      <div
        v-else
        data-part="trace"
      >
        <p v-if="desk.use">
          This month: {{ plural(desk.use.calls, 'AI call') }}, {{ desk.use.tokens.toLocaleString('en-IN') }} tokens.
        </p>
        <p class="muted">
          Open a piece of work to see each step, the model, the time and the cost.
        </p>
        <ul class="list">
          <TaskLine
            v-for="task in tasks"
            :key="task.id"
            :task="task"
            @open="openTask"
          />
        </ul>
      </div>
    </template>
  </section>
</template>

<style scoped>
.desk {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  box-sizing: border-box;
  width: 100%;
  min-width: 0;
}
.desk > * {
  min-width: 0;
  max-width: 100%;
}
.back {
  align-self: flex-start;
}
.head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.375rem;
  padding: 1rem;
}
.head h1,
.head p {
  margin: 0;
}
.who {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}
.tabs {
  display: flex;
  overflow-x: auto;
  border-bottom: 1px solid var(--p-content-border-color);
}
.tabs button {
  padding: 0.625rem 0.75rem;
  border: 0;
  border-bottom: 3px solid transparent;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}
.tabs button[aria-pressed='true'] {
  border-bottom-color: var(--p-primary-color);
  color: var(--p-primary-700);
}
.search {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}
.search input {
  flex: 1;
  min-width: 0;
  padding: 0.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
  font: inherit;
}
h2 {
  font-size: 1rem;
  margin: 1rem 0 0.5rem;
}
.list,
.lines {
  margin: 0;
  padding: 0;
  list-style: none;
}
.lines {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.lines li {
  padding: 0.625rem 0.875rem;
}
.lines p {
  margin: 0 0 0.25rem;
  overflow-wrap: anywhere;
}
.meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 0.75rem;
  font-size: 0.8125rem;
}
.job ul {
  margin: 0;
  padding-left: 1.25rem;
}
</style>
