<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import FillWithRecords from '@/components/builder/FillWithRecords.vue'
import ConversationList from '@/components/conversation/ConversationList.vue'
import ConversationView from '@/components/conversation/ConversationView.vue'
import BetweenTeams from '@/components/office/BetweenTeams.vue'
import CatalogDrawer from '@/components/office/CatalogDrawer.vue'
import EmployeePanel from '@/components/office/EmployeePanel.vue'
import HireBox from '@/components/office/HireBox.vue'
import DeskCard from '@/components/office/DeskCard.vue'
import OfficeList from '@/components/office/OfficeList.vue'
import OfficeScene from '@/components/office/OfficeScene.vue'
import OrgTree from '@/components/office/OrgTree.vue'
import PostCatalogCard from '@/components/office/PostCatalogCard.vue'
import ProcessLens from '@/components/office/ProcessLens.vue'
import RunningProcesses from '@/components/office/RunningProcesses.vue'
import TeamCatalogCard from '@/components/office/TeamCatalogCard.vue'
import SidePanel from '@/components/common/SidePanel.vue'
import { useFollowing } from '@/composables/useFollowing.js'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useRemembered } from '@/composables/useRemembered.js'
import { useSelectedMember } from '@/composables/useSelectedMember.js'
import { dropOn, hintOf, NOTHING, pick, unpick } from '@/lib/catalogPick.js'
import { lookOf } from '@/lib/figures.js'
import { formatCount, formatDays, formatMoney, formatMoment } from '@/lib/format.js'
import { deskWords, livePollDelay, nowSentence, pairsOf, stateWord } from '@/lib/live.js'
import { layoutRooms, roomState } from '@/lib/office.js'
import { partsOf } from '@/lib/orgTree.js'
import { useLiveStatusStore } from '@/stores/live.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** Who works here and what happens now: as rooms, as a chart, or as a list. */

const session = useSessionStore()
const org = useOrgStore()
const live = useLiveStatusStore()
const route = useRoute()
const router = useRouter()
const { openTask } = useOpenTask()
const { selectedMemberId, openMember, closeMember } = useSelectedMember()
const scene = useTemplateRef('scene')

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (!companyId) return
    org.load(companyId)
    live.load(companyId)
  },
  { immediate: true },
)
const look = () => live.load(session.currentCompanyId)
useFollowing(
  look,
  () => livePollDelay(live.data),
  () => Boolean(session.currentCompanyId),
)
const retry = () => org.load(session.currentCompanyId, { force: true })

/** The view stands in the address. A phone starts with the list, where everything is readable. */
const VIEWS = [
  { key: 'rooms', label: 'Rooms' },
  { key: 'chart', label: 'Chart' },
  { key: 'list', label: 'List' },
]
const narrow = window.matchMedia('(max-width: 47.99rem)')
const view = computed(() =>
  VIEWS.some(({ key }) => key === route.query.view)
    ? route.query.view
    : narrow.matches
      ? 'list'
      : 'rooms',
)
const showView = (key) => router.replace({ query: { ...route.query, view: key } })

const nowById = computed(
  () => new Map((live.data?.members ?? []).map((each) => [each.member_id, each])),
)
const looks = computed(() =>
  Object.fromEntries(
    (org.graph?.members ?? []).map((member, index) => [member.id, lookOf(member, index)]),
  ),
)

const peopleById = computed(
  () => new Map((live.data?.people ?? []).map((each) => [each.member_id, each])),
)

/** What a person has to do, in a few words; people have no live state. */
function personWords(member) {
  const found = peopleById.value.get(member.id)
  if (!found) return ''
  return [
    found.to_do && `${found.to_do} to do`,
    found.handed_in && `${found.handed_in} handed in`,
  ]
    .filter(Boolean)
    .join(' · ')
}

/** @param {object} member */
function desk(member) {
  const now = nowById.value.get(member.id)
  if (member.kind === 'human') {
    const words = personWords(member)
    return {
      member,
      state: undefined,
      words,
      label: `${member.display_name}, ${member.title}, person.${words ? ` ${words}.` : ''}`,
    }
  }
  const kind = member.kind === 'ai' ? 'AI employee' : 'person'
  const sentence = now ? nowSentence(now, org.nameOf) : ''
  return {
    member,
    state: now?.state,
    words: now ? deskWords(now, org.nameOf) : '',
    label: `${member.display_name}, ${member.title}, ${kind}. ${sentence || stateWord(now?.state)}`.trim(),
  }
}
const desks = computed(() => (org.graph?.members ?? []).map(desk))

/** One number for each room that has one to show. */
function written(room) {
  const value =
    room.unit === 'money'
      ? formatMoney(room.value)
      : room.unit === 'days'
        ? formatDays(room.value)
        : formatCount(room.value)
  let label = room.label.toLowerCase()
  // "5 days" and "Days of stock left" would read "days days"
  if (room.unit === 'days') label = label.replace(/^days /, '')
  // "1 open tasks" would not do
  else if (room.unit !== 'money' && room.value === 1) {
    label = label.replace('enquiries', 'enquiry').replace(/(job|order|invoice|task)s\b/, '$1')
  }
  return { value, label }
}
const numbers = computed(
  () => new Map((live.data?.rooms ?? []).map((room) => [room.department_id, written(room)])),
)

const plan = computed(() => {
  if (!org.graph?.members.length || !org.graph.departments.length) return null
  return layoutRooms(
    org.graph.departments,
    org.graph.members.map((member) => ({ id: member.id, departmentId: member.department_id })),
  )
})
const rooms = computed(() => {
  if (!plan.value) return []
  const byId = new Map(desks.value.map((each) => [each.member.id, each]))
  // In the order of the departments, as a list reads; where a room stands is the plan's matter
  const order = org.graph.departments.map(({ id }) => id)
  const inOrder = [...plan.value.rooms].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id))
  return inOrder.map((room) => {
    const people = room.people.map((person) => byId.get(person.id))
    return {
      id: room.id,
      name: room.name,
      desks: people,
      state: roomState(people.map((each) => each.state)),
      number: numbers.value.get(room.id) ?? null,
    }
  })
})
const pairs = computed(() => pairsOf(live.data?.handovers ?? []))

// --- What is open at the right ----------------------------------------------------------------

/** @param {Record<string, string | undefined>} changes */
function query(changes) {
  const next = { ...route.query, ...changes }
  for (const key of Object.keys(next)) if (next[key] === undefined) delete next[key]
  return router.push({ query: next })
}

const conversationId = computed(() => route.query.conversation ?? null)
const roomId = computed(() => route.query.room ?? null)
const member = computed(() => org.membersById.get(selectedMemberId.value) ?? null)

/** The owner closed the panel: it stays closed, also for the next employee. */
const { value: panel } = useRemembered('office.panel', () => 'open')
/** On a phone there is only room for the card; "More" opens the rest. */
const wanted = ref(false)
watch(selectedMemberId, () => (wanted.value = false))

// Only the rooms have a card. In the list and the chart, the panel is all there is to open
const showsMember = computed(
  () =>
    member.value &&
    (view.value !== 'rooms' || wanted.value || (!narrow.matches && panel.value === 'open')),
)
const showsCard = computed(
  () => member.value && view.value === 'rooms' && !(narrow.matches && wanted.value),
)

function select(id) {
  if (id === selectedMemberId.value) return
  query({ member: id, conversation: undefined, room: undefined })
}
function more() {
  panel.value = 'open'
  wanted.value = true
}
function closePanel() {
  const id = selectedMemberId.value
  wanted.value = false
  // Closing it in the list says nothing about the rooms
  if (view.value !== 'rooms') return closeMember()
  panel.value = 'closed'
  // The keyboard goes back to where it came from
  if (id) nextTick(() => scene.value?.focusDesk(id))
}
function closeCard() {
  const id = selectedMemberId.value
  closeMember()
  scene.value?.focusDesk(id)
}
const showConversation = (taskId) => query({ conversation: taskId })
const showRoom = (id) => query({ room: id, member: undefined, conversation: undefined })

watch(selectedMemberId, (id) => id && scene.value?.reveal(id), { flush: 'post' })

const roomName = computed(() => org.departmentsById.get(roomId.value)?.name ?? 'Room')

// --- The catalog (S45-10, draft B): one button, a panel beside the office, a card -------------

const catalog = useTemplateRef('catalog')
const catalogButton = useTemplateRef('catalogButton')
const catalogOpen = ref(false)
const picking = ref(NOTHING)
/** The card that is open: { item, target }. */
const catalogCard = ref(null)
const hint = computed(() => hintOf(picking.value))

watch(
  () => session.currentCompanyId,
  () => {
    catalogOpen.value = false
    picking.value = NOTHING
    catalogCard.value = null
  },
)

function toggleCatalog() {
  catalogOpen.value = !catalogOpen.value
  if (catalogOpen.value) nextTick(() => catalog.value?.focusHeading())
  else picking.value = NOTHING
}
function catalogShown(open) {
  catalogOpen.value = open
  // Closed by its own button or Esc: the keyboard goes back to "Open catalog"
  if (!open && !picking.value.item) nextTick(() => catalogButton.value?.$el?.focus())
}
function pickItem(item) {
  picking.value = pick(picking.value, item)
  // The chart has no rooms: the rooms (or on a phone the list) are shown to choose from
  if (picking.value.item && view.value === 'chart') showView(narrow.matches ? 'list' : 'rooms')
}
function openCatalogCard(found) {
  if (!found) return
  catalogCard.value = found
}
function stopPicking() {
  const item = picking.value.item
  if (!item) return
  picking.value = unpick()
  catalogOpen.value = true
  nextTick(() => catalog.value?.focusItem(item))
}
function onKey(event) {
  if (event.key === 'Escape' && picking.value.item && !catalogCard.value) stopPicking()
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

/** A room press puts the picked item there; with nothing picked it shows its conversations. */
function pressRoom(id) {
  const { state, card } = dropOn(picking.value, {
    kind: 'room',
    id,
    name: org.departmentsById.get(id)?.name ?? '',
  })
  if (!card) return showRoom(id)
  picking.value = state
  openCatalogCard(card)
}
function droppedItem({ item, target }) {
  const { state, card } = dropOn(picking.value, target, item)
  picking.value = state
  openCatalogCard(card)
}
function closeCatalogCard() {
  catalogCard.value = null
}
function catalogAdded() {
  catalog.value?.reload()
}

// --- What the strip at the bottom says ----------------------------------------------------------

/** What needs the owner comes first; an office without work says what comes next. */
const strip = computed(() => {
  if (!live.data || !org.graph) return null
  const asks = live.data.members.find(({ state }) => state === 'waits_for_you')
  if (asks) {
    return {
      asks: true,
      words: `${org.nameOf(asks.member_id)} needs your answer: ${asks.title}`,
      taskId: asks.task_id,
    }
  }
  if (live.data.members.some(({ task_id: task }) => task)) return null
  const planned = live.data.members
    .filter((each) => each.next?.starts_at)
    .sort((a, b) => a.next.starts_at.localeCompare(b.next.starts_at))[0]
  const ceo = org.tree[0]?.member
  return {
    asks: false,
    words: planned
      ? `It is quiet. Next: ${org.nameOf(planned.member_id)} ${formatMoment(planned.next.starts_at)}.`
      : 'It is quiet. Nothing is planned.',
    ceo: session.isOwner && ceo?.kind === 'ai' ? ceo : null,
  }
})

// --- The chart of before ------------------------------------------------------------------------

/** The process the owner looks at, if any: the chart numbers who takes part. */
const chosenProcess = ref(null)
watch(
  () => session.currentCompanyId,
  () => (chosenProcess.value = null),
)
const parts = computed(() => {
  const shown = org.graph?.processes?.find(({ key }) => key === chosenProcess.value)
  return shown ? partsOf(shown) : null
})
const chartNow = computed(
  () => live.data && { members: nowById.value, pairs: pairs.value, nameOf: org.nameOf },
)
</script>

<template>
  <section class="office">
    <h1 class="visually-hidden">
      Office
    </h1>
    <div class="office-main">
      <div class="office-bar">
        <div
          class="views"
          role="group"
          aria-label="How to show the office"
        >
          <button
            v-for="each in VIEWS"
            :key="each.key"
            type="button"
            :aria-pressed="view === each.key"
            @click="showView(each.key)"
          >
            {{ each.label }}
          </button>
        </div>
        <Button
          v-if="session.isOwner && org.graph"
          ref="catalogButton"
          :label="catalogOpen ? 'Close catalog' : 'Open catalog'"
          class="catalog-button"
          :aria-expanded="catalogOpen"
          @click="toggleCatalog"
        />
        <div
          v-if="view === 'rooms' && plan"
          class="zoom-buttons"
          role="group"
          aria-label="Zoom"
        >
          <button
            type="button"
            aria-label="Nearer"
            @click="scene?.zoomBy(1.35)"
          >
            +
          </button>
          <button
            type="button"
            aria-label="Further"
            @click="scene?.zoomBy(1 / 1.35)"
          >
            −
          </button>
          <button
            type="button"
            aria-label="Show everything"
            @click="scene?.showAll()"
          >
            ⤢
          </button>
        </div>
      </div>

      <Message
        v-if="org.error"
        severity="error"
        class="office-message"
      >
        {{ org.error.message }}
        <Button
          label="Try again"
          link
          size="small"
          @click="retry"
        />
      </Message>
      <p
        v-else-if="!org.graph"
        class="office-message muted"
      >
        Loading your team...
      </p>
      <p
        v-else-if="!plan"
        class="office-message muted"
      >
        This company has no employees yet.
      </p>

      <OfficeScene
        v-else-if="view === 'rooms'"
        ref="scene"
        :goods="org.graph?.office_goods"
        :plan="plan"
        :looks="looks"
        :company-name="session.currentMembership.company_name"
        :desks="desks"
        :rooms="rooms"
        :pairs="pairs"
        :recent="live.data?.recent ?? null"
        :chosen-id="selectedMemberId"
        :picking="picking.item?.title ?? null"
        @select="select"
        @room="pressRoom"
        @nothing="closeMember"
        @drop-item="droppedItem"
      >
        <template #card>
          <DeskCard
            v-if="showsCard"
            :key="member.id"
            :member="member"
            :look="looks[member.id]"
            :now="nowById.get(member.id)"
            :name-of="org.nameOf"
            @close="closeCard"
            @conversation="showConversation"
            @more="more"
          />
        </template>
      </OfficeScene>

      <div
        v-else
        class="office-scroll"
      >
        <FillWithRecords
          v-if="session.isOwner && session.currentMembership.is_sample"
          :company-id="session.currentCompanyId"
          @asked="look"
        />
        <template v-if="view === 'list'">
          <OfficeList
            :rooms="rooms"
            :looks="looks"
            :chosen-id="selectedMemberId"
            :picking="picking.item?.title ?? null"
            @select="openMember"
            @room="pressRoom"
          />
          <HireBox
            v-if="session.isOwner"
            :company-id="session.currentCompanyId"
            @asked="openTask($event.id)"
          />
        </template>
        <template v-else>
          <RunningProcesses
            v-if="live.data?.processes.length"
            :processes="live.data.processes"
            @open="openTask"
          />
          <ProcessLens
            v-if="org.graph.processes?.length"
            v-model="chosenProcess"
            :processes="org.graph.processes"
          />
          <OrgTree
            :roots="org.tree"
            :live="chartNow"
            :parts="parts"
            @select="openMember"
            @open="openTask"
          />
        </template>
        <details v-if="org.graph.limits.length">
          <summary>What no AI employee may ever do here</summary>
          <dl>
            <template
              v-for="limit in org.graph.limits"
              :key="limit.title"
            >
              <dt>{{ limit.title }}</dt>
              <dd>{{ limit.text }}</dd>
            </template>
          </dl>
        </details>
      </div>

      <!-- Who has just created a company lands here, and it is still empty -->
      <div
        v-if="view === 'rooms' && plan && session.isOwner && session.currentMembership.is_sample"
        class="first-box"
      >
        <FillWithRecords
          :company-id="session.currentCompanyId"
          @asked="look"
        />
      </div>

      <div
        class="pick-hint"
        :class="{ shown: hint }"
        role="status"
      >
        <template v-if="hint">
          <span>{{ hint }}</span>
          <Button
            label="Stop"
            size="small"
            severity="secondary"
            @click="stopPicking"
          />
        </template>
      </div>

      <CatalogDrawer
        v-if="session.isOwner && session.currentCompanyId"
        ref="catalog"
        :open="catalogOpen"
        :company-id="session.currentCompanyId"
        :picked="picking.item"
        @update:open="catalogShown"
        @pick="pickItem"
        @show="openCatalogCard({ item: $event, target: null })"
      />

      <div
        v-if="view === 'rooms' && strip && !showsCard"
        class="strip"
        :class="{ asks: strip.asks }"
        role="status"
      >
        <span>{{ strip.words }}</span>
        <Button
          v-if="strip.asks"
          label="See what is asked"
          size="small"
          @click="openTask(strip.taskId)"
        />
        <Button
          v-else-if="strip.ceo"
          :label="`Ask ${strip.ceo.display_name} for something`"
          size="small"
          @click="select(strip.ceo.id), more()"
        />
      </div>
    </div>

    <template v-if="session.isOwner && session.currentCompanyId">
      <TeamCatalogCard
        :company-id="session.currentCompanyId"
        :team-key="catalogCard?.item.kind === 'team' ? catalogCard.item.key : null"
        :target="catalogCard?.target ?? null"
        @close="closeCatalogCard"
        @added="catalogAdded"
      />
      <PostCatalogCard
        :company-id="session.currentCompanyId"
        :post-key="catalogCard?.item.kind === 'post' ? catalogCard.item.key : null"
        :target="catalogCard?.target ?? null"
        @close="closeCatalogCard"
        @added="catalogAdded"
      />
    </template>

    <SidePanel
      v-if="conversationId"
      title="Conversation"
      @close="query({ conversation: undefined })"
    >
      <ConversationView
        :company-id="session.currentCompanyId"
        :task-id="conversationId"
      />
    </SidePanel>
    <SidePanel
      v-else-if="roomId"
      :title="`${roomName}: conversations`"
      @close="query({ room: undefined })"
    >
      <BetweenTeams
        v-if="session.isOwner && session.hasPack('client_work')"
        :company-id="session.currentCompanyId"
        :department-id="roomId"
      />
      <ConversationList
        :company-id="session.currentCompanyId"
        :department-id="roomId"
        @open="showConversation"
      />
    </SidePanel>
    <SidePanel
      v-else-if="showsMember"
      :title="member.display_name"
      @close="closePanel"
    >
      <EmployeePanel
        :key="member.id"
        :member-id="member.id"
        @close="closeMember"
      />
    </SidePanel>
  </section>
</template>

<style scoped>
.office {
  position: relative;
  display: flex;
  flex: 1;
  min-height: 0;
}

.office-main {
  position: relative;
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  background: #dcebdd;
}

.office-bar {
  position: absolute;
  z-index: 4;
  top: 0.75rem;
  right: 0.75rem;
  left: 0.75rem;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  pointer-events: none;
}

.views,
.zoom-buttons {
  display: flex;
  padding: 4px;
  border-radius: 13px;
  background: #fffffff2;
  box-shadow: 0 4px 18px #17352b24;
  pointer-events: auto;
}

.zoom-buttons {
  flex-direction: column;
  height: max-content;
}

.catalog-button {
  flex: none;
  margin-right: auto;
  margin-left: 0.5rem;
  box-shadow: 0 4px 18px #17352b24;
  pointer-events: auto;
}

@media (max-width: 47.99rem) {
  .views button {
    padding: 0 0.625rem;
  }
}

/* Always there, so a reader hears the hint when it comes; empty and flat while nothing is picked */
.pick-hint {
  position: absolute;
  z-index: 7;
  top: 4rem;
  left: 50%;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  width: max-content;
  max-width: calc(100% - 1.5rem);
  transform: translateX(-50%);
  pointer-events: none;
}

.pick-hint.shown {
  padding: 0.625rem 1rem;
  border-radius: 13px;
  background: var(--p-primary-700);
  box-shadow: 0 4px 18px #17352b33;
  color: #fff;
  font-weight: 600;
  pointer-events: auto;
}

.views button {
  min-height: 2.25rem;
  padding: 0 0.875rem;
  border: 0;
  border-radius: 9px;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.views button[aria-pressed='true'] {
  background: var(--p-primary-700);
  color: #fff;
}

.zoom-buttons button {
  width: 2.5rem;
  height: 2.5rem;
  border: 0;
  border-radius: 9px;
  background: none;
  font: inherit;
  font-size: 1.25rem;
  cursor: pointer;
}

.zoom-buttons button:hover {
  background: var(--p-surface-100);
}

.first-box {
  position: absolute;
  z-index: 5;
  top: 4.5rem;
  left: 50%;
  width: min(34rem, calc(100% - 1.5rem));
  max-height: calc(100% - 9rem);
  overflow: auto;
  transform: translateX(-50%);
}

.office-message {
  margin: 4.5rem 1rem 0;
}

.office-scroll {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 1.25rem;
  min-height: 0;
  overflow: auto;
  padding: 4.5rem 1rem 3rem;
  background: var(--p-surface-50);
}

.strip {
  position: absolute;
  z-index: 5;
  bottom: 0.875rem;
  left: 0.875rem;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
  max-width: calc(100% - 1.75rem);
  padding: 0.625rem 1rem;
  border-radius: 13px;
  background: #fffffff2;
  box-shadow: 0 4px 18px #17352b24;
  font-weight: 550;
}

.strip.asks {
  box-shadow:
    0 0 0 2.5px var(--p-amber-400),
    0 8px 26px #17352b33;
}

summary {
  color: var(--p-primary-color);
  font-weight: 500;
  cursor: pointer;
}

dt {
  margin-top: 0.5rem;
  font-weight: 600;
}

dd {
  margin: 0;
}
</style>
