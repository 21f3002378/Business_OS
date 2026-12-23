<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import MonthPick from '@/components/social/MonthPick.vue'
import PostCard from '@/components/social/PostCard.vue'
import { byDay, dayLabel, inDayOrder, monthLabel, weekdayNames, weeksOf } from '@/lib/social.js'
import { useSessionStore } from '@/stores/session.js'
import { onCalendar, useSocialStore } from '@/stores/social.js'

/**
 * **Calendar**: the posts of the month's plan in use, in a grid on a wide screen and a list by
 * week on a phone. A press opens the post below, with its texts and presses. The days are
 * code's (D284): the calendar only shows them.
 */

const social = useSocialStore()
const session = useSessionStore()
const language = computed(() => session.user?.language ?? 'en')

const problem = ref('')
const openedId = ref(null)

async function load() {
  problem.value = ''
  try {
    await social.loadCalendar()
  } catch (error) {
    problem.value = error.message
  }
}
watch(
  () => social.month,
  (month) => {
    openedId.value = null
    if (!social.calendar || social.calendar.month !== month) load()
  },
  { immediate: true },
)

/** The calendar of the month on screen; null while it loads. */
const shown = computed(() =>
  social.calendar && (!social.month || social.calendar.month === social.month)
    ? social.calendar
    : null,
)
const posts = computed(() => inDayOrder((shown.value?.posts ?? []).filter(onCalendar)))
const days = computed(() => byDay(posts.value))
const weeks = computed(() => (shown.value ? weeksOf(shown.value.month) : []))
const names = computed(() => weekdayNames(language.value))
const month = computed(() => (shown.value ? monthLabel(shown.value.month, language.value) : ''))
/** For the phone: only the weeks with a post, each with its posts in order. */
const weeksWithPosts = computed(() =>
  weeks.value
    .map((week) => ({
      first: week.find(Boolean),
      posts: week.filter(Boolean).flatMap((day) => days.value[day] ?? []),
    }))
    .filter((week) => week.posts.length),
)
const opened = computed(() => posts.value.find((post) => post.id === openedId.value) ?? null)

const open = (post) => {
  openedId.value = openedId.value === post.id ? null : post.id
}
const dayNumber = (day) => Number(day.slice(8))
</script>

<template>
  <div class="post-calendar">
    <div class="top">
      <MonthPick @problem="(text) => (problem = text)" />
    </div>

    <LoadError
      v-if="problem && !shown"
      :message="problem"
      @retry="load"
    />
    <p
      v-else-if="!shown"
      class="muted"
    >
      Loading the calendar...
    </p>
    <template v-else>
      <p
        v-if="!posts.length"
        class="muted"
      >
        No posts planned for {{ month }}. Plan the month first.
      </p>

      <table
        v-if="posts.length"
        class="grid"
      >
        <caption class="visually-hidden">
          {{ month }}
        </caption>
        <thead>
          <tr>
            <th
              v-for="name in names"
              :key="name"
              scope="col"
            >
              {{ name }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(week, at) in weeks"
            :key="at"
          >
            <td
              v-for="(day, column) in week"
              :key="column"
              :class="{ outside: !day }"
            >
              <template v-if="day">
                <span class="number">{{ dayNumber(day) }}</span>
                <button
                  v-for="post in days[day] ?? []"
                  :key="post.id"
                  type="button"
                  class="post"
                  :class="post.state"
                  :aria-expanded="openedId === post.id"
                  @click="open(post)"
                >
                  <strong>{{ post.platform_name }}</strong>
                  <span>{{ post.state_label }}</span>
                </button>
              </template>
            </td>
          </tr>
        </tbody>
      </table>

      <ol
        v-if="posts.length"
        class="weeks"
      >
        <li
          v-for="week in weeksWithPosts"
          :key="week.first"
        >
          <h3>Week of {{ dayLabel(week.first, language) }}</h3>
          <button
            v-for="post in week.posts"
            :key="post.id"
            type="button"
            class="post"
            :class="post.state"
            :aria-expanded="openedId === post.id"
            @click="open(post)"
          >
            <span class="when">{{ dayLabel(post.day, language) }}</span>
            <strong>{{ post.platform_name }}</strong>
            <span>{{ post.state_label }}</span>
          </button>
        </li>
      </ol>

      <div
        v-if="opened"
        class="opened"
        aria-live="polite"
      >
        <PostCard :post="opened" />
        <Button
          label="Close"
          severity="secondary"
          text
          size="small"
          @click="openedId = null"
        />
      </div>

      <Message
        v-if="problem"
        severity="error"
        :closable="false"
      >
        {{ problem }}
      </Message>
    </template>
  </div>
</template>

<style scoped>
.post-calendar {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
p {
  margin: 0;
}
.grid {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
}
.grid th {
  padding: 0.35rem;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  text-align: left;
}
.grid td {
  height: 5.5rem;
  padding: 0.3rem;
  vertical-align: top;
  border: 1px solid var(--p-content-border-color, #eee);
}
.grid td.outside {
  background: var(--p-surface-50, #fafafa);
}
.number {
  display: block;
  font-size: 0.8rem;
  color: var(--p-text-muted-color);
  margin-bottom: 0.2rem;
}
.post {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.05rem;
  width: 100%;
  margin-bottom: 0.25rem;
  padding: 0.3rem 0.45rem;
  border: 0;
  border-left: 3px solid var(--p-primary-color);
  border-radius: 0.35rem;
  background: var(--p-primary-50, #eef6f3);
  font: inherit;
  font-size: 0.8rem;
  text-align: left;
  cursor: pointer;
  overflow-wrap: anywhere;
}
.post.proposed,
.post.waiting_for_clip {
  border-left-color: var(--p-amber-500, #d97706);
  background: var(--p-amber-50, #fffbeb);
}
.post.posted {
  border-left-color: var(--p-surface-400, #9ca3af);
  background: var(--p-surface-100, #f3f4f6);
}
.post:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
.weeks {
  display: none;
  list-style: none;
  margin: 0;
  padding: 0;
  flex-direction: column;
  gap: 1rem;
}
.weeks h3 {
  margin: 0 0 0.4rem;
  font-size: 0.95rem;
}
.weeks .post {
  font-size: 0.95rem;
  padding: 0.55rem 0.7rem;
  margin-bottom: 0.4rem;
}
.opened {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.4rem;
  max-width: 34rem;
}
.opened > :first-child {
  align-self: stretch;
}
.visually-hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
@media (max-width: 48rem) {
  .grid {
    display: none;
  }
  .weeks {
    display: flex;
  }
}
</style>
