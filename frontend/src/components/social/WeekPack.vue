<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, onBeforeUnmount, ref, watch } from 'vue'

import { packUrl } from '@/api/social.js'
import LoadError from '@/components/common/LoadError.vue'
import PostCard from '@/components/social/PostCard.vue'
import { formatDay } from '@/lib/format.js'
import { mondayOf } from '@/lib/social.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * **This week**: the week's pack. Each post with its file or link and its texts to copy, and
 * **Download all** as one zip. The owner posts and marks **I posted it**; the app posts nothing.
 */

const emit = defineEmits(['go'])

const POLL_MS = 3000
const MOST_WAIT_MS = 120000

const social = useSocialStore()

const weeks = [
  { key: 0, label: 'This week' },
  { key: 1, label: 'Next week' },
]
const which = ref(0)
const monday = computed(() => mondayOf(new Date(), which.value))

const problem = ref('')
const loadProblem = ref('')
const notice = ref('')
const starting = ref(false)

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

const pack = computed(() =>
  social.week?.monday === monday.value ? social.week : null,
)
const posts = computed(() => pack.value?.posts ?? [])
const earlier = computed(() => pack.value?.earlier ?? [])
const waitingForTexts = (post) =>
  ['planned', 'waiting_for_clip'].includes(post.state) && !Object.keys(post.texts).length
const busy = computed(() => posts.value.some((post) => post.writing))
const needsTexts = computed(() =>
  posts.value.some((post) => waitingForTexts(post) && !post.writing),
)
const zip = computed(() => (social.companyId ? packUrl(social.companyId, monday.value) : ''))

function wait(since) {
  stop()
  timer = setTimeout(async () => {
    try {
      const found = await social.loadWeek(monday.value)
      if (!found.posts.some((post) => post.writing)) return
    } catch (error) {
      problem.value = error.message
      return
    }
    if (Date.now() - since < MOST_WAIT_MS) wait(since)
  }, POLL_MS)
}

async function load() {
  loadProblem.value = ''
  stop()
  try {
    const found = await social.loadWeek(monday.value)
    if (found.posts.some((post) => post.writing)) wait(Date.now())
  } catch (error) {
    loadProblem.value = error.message
  }
}
watch(monday, load, { immediate: true })

async function makePack() {
  problem.value = notice.value = ''
  starting.value = true
  try {
    const answer = await social.startWeek()
    notice.value = answer.started
      ? 'Nikhil is asked for the texts of the week.'
      : 'The week was asked for today already.'
    await social.loadWeek(monday.value)
    wait(Date.now())
  } catch (error) {
    problem.value = error.message
  } finally {
    starting.value = false
  }
}

const range = computed(() =>
  pack.value ? `${formatDay(pack.value.monday)} to ${formatDay(pack.value.sunday)}` : '',
)
</script>

<template>
  <div class="week-pack">
    <div
      class="week-pick"
      role="group"
      aria-label="Week"
    >
      <button
        v-for="each in weeks"
        :key="each.key"
        type="button"
        :aria-pressed="which === each.key"
        @click="which = each.key"
      >
        {{ each.label }}
      </button>
    </div>

    <LoadError
      v-if="loadProblem && !pack"
      :message="loadProblem"
      @retry="load"
    />
    <p
      v-else-if="!pack"
      class="muted"
    >
      Loading the week...
    </p>
    <template v-else>
      <div class="summary">
        <p>
          <span class="big">{{ posts.length }}</span>
          <span class="muted"> posts · {{ range }}</span>
        </p>
        <div
          v-if="posts.length"
          class="actions"
        >
          <Button
            v-if="!pack.too_big"
            as="a"
            :href="zip"
            download
            label="Download all"
          />
          <p
            v-else
            class="muted"
          >
            The files are larger than {{ pack.most_mb }} MB together. Download the files one by
            one.
          </p>
          <p
            v-if="needsTexts && which !== 0"
            class="muted"
          >
            The texts are made for the week that is running. Come back on Monday for this week.
          </p>
          <Button
            v-else-if="needsTexts"
            label="Make this week's pack"
            severity="secondary"
            outlined
            :loading="starting"
            @click="makePack"
          />
        </div>
        <p
          v-if="busy"
          class="muted"
          role="status"
        >
          Nikhil is writing the texts…
        </p>
      </div>

      <div
        v-if="!posts.length"
        class="empty"
      >
        <p class="muted">
          No posts this week. Use a plan first, under Plan.
        </p>
        <Button
          label="Open the plan"
          severity="secondary"
          outlined
          @click="emit('go', 'plan')"
        />
      </div>

      <Message
        v-if="problem"
        severity="error"
        :closable="false"
      >
        {{ problem }}
      </Message>
      <Message
        v-if="notice"
        severity="success"
        :closable="false"
      >
        {{ notice }}
      </Message>

      <ol class="posts">
        <li
          v-for="post in posts"
          :key="post.id"
        >
          <PostCard :post="post" />
        </li>
      </ol>

      <section v-if="earlier.length">
        <h3>Earlier, not marked as posted</h3>
        <ol class="posts">
          <li
            v-for="post in earlier"
            :key="post.id"
          >
            <PostCard :post="post" />
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
.week-pack {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
p {
  margin: 0;
}
.week-pick {
  display: inline-flex;
  align-self: flex-start;
  padding: 0.2rem;
  border-radius: 2rem;
  background: var(--p-surface-100, #f1f1f1);
}
.week-pick button {
  border: 0;
  background: none;
  padding: 0.4rem 0.9rem;
  border-radius: 2rem;
  font: inherit;
  font-size: 0.9rem;
  cursor: pointer;
  color: var(--p-text-muted-color);
}
.week-pick button[aria-pressed='true'] {
  background: var(--p-content-background, #fff);
  color: var(--p-text-color);
  font-weight: 600;
  box-shadow: 0 1px 2px rgb(0 0 0 / 0.08);
}
.week-pick button:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
.summary {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.big {
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.1;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}
.empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.6rem;
}
h3 {
  margin: 0.5rem 0 0.6rem;
  font-size: 1rem;
}
.posts {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
  gap: 0.9rem;
}
@media (max-width: 30rem) {
  .posts {
    grid-template-columns: 1fr;
  }
}
</style>
