<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import PostCatalogCard from '@/components/office/PostCatalogCard.vue'
import TeamCatalogCard from '@/components/office/TeamCatalogCard.vue'
import ProposalCard from '@/components/results/ProposalCard.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useManagementStore } from '@/stores/management.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/**
 * The CEO's open cards of the weekly look, with "Look now" and, while the company has no weekly
 * look, "Start the weekly look" (S45-06, D281). Owner only: for staff nothing is shown and
 * nothing is asked. A team or a post card opens HR's card or the post's card; the proposal is
 * done when that card's "Add" succeeds.
 */

const props = defineProps({
  /** Only these cards (the ones a look made); null: every open card. */
  only: { type: Array, default: null },
  /** Show the heading "From <the CEO> this week". */
  heading: { type: Boolean, default: false },
})

const session = useSessionStore()
const org = useOrgStore()
const store = useManagementStore()
const { openTask } = useOpenTask()

const companyId = computed(() => session.currentCompanyId)
const owner = computed(() => session.isOwner)
const head = computed(() => org.head?.display_name ?? 'The CEO')

watch(
  companyId,
  (id) => {
    if (id) store.load(id)
  },
  { immediate: true },
)

const cards = computed(() => {
  const all = store.proposals ?? []
  if (!props.only) return all
  const wanted = new Set(props.only)
  return all.filter((each) => wanted.has(each.id))
})
/** Of the cards a look made, how many are answered (or replaced) already. */
const answered = computed(() =>
  props.only && store.proposals ? props.only.length - cards.value.length : 0,
)

const busy = ref({})
const problem = ref('')
const note = ref('')
const starting = ref(false)
const teamKey = ref(null)
const postKey = ref(null)
const proposalId = ref(null)

/**
 * @param {string} id
 * @param {'do' | 'not_now' | 'later'} name
 * @param {() => Promise<unknown>} request
 */
async function act(id, name, request) {
  if (busy.value[id]) return null
  busy.value = { ...busy.value, [id]: name }
  problem.value = ''
  note.value = ''
  try {
    return await request()
  } catch (error) {
    problem.value = error.message
    // Answered already, perhaps in another tab: show what is open now
    if (error.status === 409) store.load(companyId.value)
    return null
  } finally {
    const rest = { ...busy.value }
    delete rest[id]
    busy.value = rest
  }
}

async function press(card) {
  const answer = await act(card.id, 'do', () => store.press(companyId.value, card.id))
  if (!answer) return
  if (answer.opens === 'team' || answer.opens === 'post') {
    proposalId.value = card.id
    if (answer.opens === 'team') teamKey.value = answer.target
    else postKey.value = answer.target
    return
  }
  if (answer.done) note.value = `Done: ${card.title}`
}

const putAway = (card) => act(card.id, 'not_now', () => store.putAway(companyId.value, card.id))
const putLater = (card) => act(card.id, 'later', () => store.putLater(companyId.value, card.id))

function closeCards() {
  teamKey.value = null
  postKey.value = null
  proposalId.value = null
}

/** The team's or the post's "Add" succeeded: the proposal is done with it. */
function added() {
  if (proposalId.value) store.drop(proposalId.value)
}

async function lookNow() {
  if (starting.value) return
  starting.value = true
  problem.value = ''
  note.value = ''
  try {
    const { task_id: taskId, started } = await store.lookNow(companyId.value)
    if (!started) note.value = 'Today’s look has started already.'
    openTask(taskId)
  } catch (error) {
    problem.value = error.message
  } finally {
    starting.value = false
  }
}

async function startLook() {
  if (starting.value) return
  starting.value = true
  problem.value = ''
  note.value = ''
  try {
    await store.setUp(companyId.value)
    note.value = `The weekly look is set up. ${head.value} will look at the week and propose.`
    store.load(companyId.value)
  } catch (error) {
    problem.value = error.message
  } finally {
    starting.value = false
  }
}
</script>

<template>
  <section
    v-if="owner && store.proposals"
    class="proposals"
    aria-label="The weekly look"
  >
    <header
      v-if="heading"
      class="head"
    >
      <h2>From {{ head }} this week</h2>
    </header>

    <p
      v-if="heading && !cards.length && store.hasWeeklyLook"
      class="muted empty"
    >
      Nothing open from {{ head }} this week.
    </p>
    <p
      v-if="answered > 0"
      class="muted empty"
    >
      {{ answered === 1 ? '1 card is answered already.' : `${answered} cards are answered already.` }}
    </p>

    <ProposalCard
      v-for="card in cards"
      :key="card.id"
      :proposal="card"
      :busy="busy[card.id] ?? ''"
      @do="press(card)"
      @not-now="putAway(card)"
      @later="putLater(card)"
    />

    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>
    <p
      v-if="note"
      class="note"
      role="status"
    >
      {{ note }}
    </p>

    <div class="look">
      <template v-if="store.hasWeeklyLook">
        <Button
          label="Look now"
          severity="secondary"
          outlined
          size="small"
          :loading="starting"
          @click="lookNow"
        />
        <small class="muted">{{ head }} looks at the week now and proposes what would help.</small>
      </template>
      <template v-else>
        <Button
          label="Start the weekly look"
          :loading="starting"
          @click="startLook"
        />
        <small class="muted">Each week {{ head }} looks at the numbers and proposes changes. Nothing changes without your press.</small>
      </template>
    </div>

    <TeamCatalogCard
      :company-id="companyId"
      :team-key="teamKey"
      :proposal-id="proposalId"
      @close="closeCards"
      @added="added"
    />
    <PostCatalogCard
      :company-id="companyId"
      :post-key="postKey"
      :proposal-id="proposalId"
      @close="closeCards"
      @added="added"
    />
  </section>
</template>

<style scoped>
.proposals {
  display: flex;
  flex-direction: column;
  gap: 0.875rem;
}

.head h2 {
  margin: 0;
  font-size: 1.1rem;
}

.empty,
.note {
  margin: 0;
}

.note {
  color: var(--p-green-700);
}

.look {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 0.75rem;
  align-items: center;
}
</style>
