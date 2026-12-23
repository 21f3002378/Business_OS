<script setup>
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, ref, useId, useTemplateRef, watch } from 'vue'

import { listPosts } from '@/api/posts.js'
import { listTeams } from '@/api/teams.js'
import AskResearcher from '@/components/office/AskResearcher.vue'
import { onPhone, startDrag } from '@/lib/catalogPick.js'

/**
 * The catalog beside the office (S45-10, draft B, D269): teams and posts that can be added, a
 * search, and Vikram for who is not sure. Pressing an item picks it, and a room of the office
 * opens its card; on a wide screen an item can be dragged onto a room too. The office stays as
 * it is behind it, so the panel holds no focus and covers nothing but its own place.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  open: { type: Boolean, default: false },
  /** The item picked now, if any: { kind, key, title }. */
  picked: { type: Object, default: null },
})
const emit = defineEmits(['update:open', 'pick', 'show'])

const id = useId()
const panel = useTemplateRef('panel')

const teams = ref([])
const posts = ref([])
const loaded = ref(false)
const problem = ref('')
const search = ref('')
// Dragging needs a mouse and room beside the panel
const wide = ref(!onPhone())

async function load() {
  problem.value = ''
  try {
    const [found, catalogue] = await Promise.all([
      listTeams(props.companyId),
      listPosts(props.companyId),
    ])
    teams.value = found.teams
    posts.value = catalogue.posts.filter((post) => !post.holder && !post.must)
    loaded.value = true
  } catch (error) {
    problem.value = error.message
  }
}

watch(
  () => [props.open, props.companyId],
  ([open], before) => {
    wide.value = !onPhone()
    const otherCompany = before && before[1] !== props.companyId
    if (otherCompany) loaded.value = false
    if (open && !loaded.value) load()
  },
  { immediate: true },
)

const words = computed(() => search.value.trim().toLocaleLowerCase())
const has = (...texts) => texts.some((text) => (text ?? '').toLocaleLowerCase().includes(words.value))
const shownTeams = computed(() =>
  words.value ? teams.value.filter((team) => has(team.title, team.about)) : teams.value,
)
const shownPosts = computed(() =>
  words.value ? posts.value.filter((post) => has(post.title, post.does, post.name)) : posts.value,
)

const teamItem = (team) => ({ kind: 'team', key: team.key, title: team.title })
const postItem = (post) => ({ kind: 'post', key: post.key, title: post.title })
const isPicked = (item) => props.picked?.kind === item.kind && props.picked?.key === item.key
const postsOf = (team) => team.posts.filter((post) => post.offered).length
const canBeAi = (post) => !post.person_only && post.offered_as_ai !== false

function choose(item) {
  emit('pick', item)
  // On a phone the panel steps aside, so the rooms can be pressed
  if (!isPicked(item) && onPhone()) emit('update:open', false)
}

function dragged(event, item) {
  startDrag(event.dataTransfer, item)
}

function showTeam(key) {
  const team = teams.value.find((each) => each.key === key)
  emit('show', { kind: 'team', key, title: team?.title ?? key })
}

function close() {
  emit('update:open', false)
}

/** Esc closes the panel, unless an item is picked: then Esc ends the pick (the office's). */
function escape() {
  if (!props.picked) close()
}

defineExpose({
  reload: load,
  focusHeading: () => panel.value?.querySelector('h2')?.focus(),
  focusItem: (item) =>
    panel.value?.querySelector(`[data-item="${item.kind}:${item.key}"]`)?.focus(),
})
</script>

<template>
  <aside
    v-if="open"
    ref="panel"
    class="catalog-drawer"
    :aria-labelledby="`${id}-title`"
    @keydown.esc="escape"
  >
    <header>
      <h2
        :id="`${id}-title`"
        tabindex="-1"
      >
        Catalog
      </h2>
      <button
        type="button"
        class="close"
        aria-label="Close the catalog"
        @click="close"
      >
        ×
      </button>
    </header>
    <div class="scroll">
      <AskResearcher
        :company-id="companyId"
        @show-team="showTeam"
      />
      <InputText
        v-model="search"
        type="search"
        placeholder="Search teams and posts"
        aria-label="Search teams and posts"
        class="search"
      />
      <p class="muted small">
        Press a team or a post, then a room. Its card opens; nothing is added before you say so.
      </p>
      <Message
        v-if="problem"
        severity="error"
        :closable="false"
      >
        {{ problem }}
      </Message>
      <p
        v-else-if="!loaded"
        class="muted"
      >
        Loading the catalog...
      </p>
      <template v-else>
        <section :aria-labelledby="`${id}-teams`">
          <h3 :id="`${id}-teams`">
            Teams
          </h3>
          <ul class="items">
            <li
              v-for="team in shownTeams"
              :key="team.key"
            >
              <button
                type="button"
                class="item"
                :data-item="`team:${team.key}`"
                :aria-pressed="isPicked(teamItem(team))"
                :draggable="wide"
                @click="choose(teamItem(team))"
                @dragstart="dragged($event, teamItem(team))"
              >
                <span class="line">
                  <b>{{ team.title }}</b>
                  <span
                    v-if="team.set_up"
                    class="chip"
                  >Set up</span>
                </span>
                <span class="muted">{{ postsOf(team) === 1 ? '1 post' : `${postsOf(team)} posts` }}</span>
                <span
                  v-if="!team.needs_met && team.missing_need"
                  class="muted need"
                >{{ team.missing_need }}</span>
              </button>
            </li>
            <li
              v-if="!shownTeams.length"
              class="muted"
            >
              No team fits these words.
            </li>
          </ul>
        </section>
        <section :aria-labelledby="`${id}-posts`">
          <h3 :id="`${id}-posts`">
            Posts
          </h3>
          <ul class="items">
            <li
              v-for="post in shownPosts"
              :key="post.key"
            >
              <button
                type="button"
                class="item"
                :data-item="`post:${post.key}`"
                :aria-pressed="isPicked(postItem(post))"
                :draggable="wide"
                @click="choose(postItem(post))"
                @dragstart="dragged($event, postItem(post))"
              >
                <span class="line">
                  <b>{{ post.title }}</b>
                  <span
                    class="badge"
                    :class="{ person: !canBeAi(post) }"
                  >{{ canBeAi(post) ? 'AI' : 'Person' }}</span>
                </span>
                <span
                  v-if="post.tested?.length && canBeAi(post)"
                  class="muted"
                >{{ post.tested[0] }}</span>
                <span
                  v-if="canBeAi(post)"
                  class="muted"
                >{{ `About ${post.credits_a_month ?? 0} credits a month` }}</span>
              </button>
            </li>
            <li
              v-if="!shownPosts.length"
              class="muted"
            >
              No open post fits these words.
            </li>
          </ul>
        </section>
      </template>
    </div>
  </aside>
</template>

<style scoped>
.catalog-drawer {
  position: absolute;
  z-index: 6;
  top: 4rem;
  bottom: 0.75rem;
  left: 0.75rem;
  display: flex;
  flex-direction: column;
  width: min(380px, calc(100% - 1.5rem));
  border-radius: 16px;
  background: #fff;
  box-shadow: 0 8px 30px #17352b33;
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0.875rem 1rem 0.5rem;
}

h2 {
  margin: 0;
  font-size: 1.25rem;
}

h3 {
  margin: 0.5rem 0;
  font-size: 0.95rem;
}

.close {
  width: 2.5rem;
  height: 2.5rem;
  border: 0;
  border-radius: 9px;
  background: none;
  font: inherit;
  font-size: 1.5rem;
  cursor: pointer;
}

.close:hover {
  background: var(--p-surface-100);
}

.scroll {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 0.75rem;
  min-height: 0;
  overflow: auto;
  padding: 0 1rem 1rem;
}

.search {
  width: 100%;
}

.small {
  margin: 0;
  font-size: 0.85rem;
}

.items {
  display: grid;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.item {
  display: grid;
  gap: 0.15rem;
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: 1px solid var(--p-surface-200);
  border-radius: 12px;
  background: #fff;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.item[draggable='true'] {
  cursor: grab;
}

.item:hover {
  border-color: var(--p-primary-300);
}

.item:focus-visible {
  outline: 3px solid var(--p-primary-500);
  outline-offset: 2px;
}

.item[aria-pressed='true'] {
  border-color: var(--p-primary-600);
  background: var(--p-primary-50);
  box-shadow: 0 0 0 2px var(--p-primary-600);
}

.item .muted {
  font-size: 0.85rem;
}

.line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

.chip,
.badge {
  padding: 0.05rem 0.45rem;
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-size: 0.75rem;
  font-weight: 600;
}

.badge.person {
  background: var(--p-surface-100);
  color: var(--p-text-muted-color);
}

.need {
  color: var(--p-text-muted-color);
}

/* A phone: a sheet from the bottom, three quarters high */
@media (max-width: 47.99rem) {
  .catalog-drawer {
    top: auto;
    right: 0;
    bottom: 0;
    left: 0;
    width: 100%;
    height: 75vh;
    border-radius: 16px 16px 0 0;
  }
}
</style>
