<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { computed, onBeforeUnmount, onMounted, reactive, ref, useId, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import MonthPick from '@/components/social/MonthPick.vue'
import PostPicture from '@/components/social/PostPicture.vue'
import { formatDay } from '@/lib/format.js'
import { dayLabel, inDayOrder, monthLabel } from '@/lib/social.js'
import { useSessionStore } from '@/stores/session.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * **Plan the month**: Zoya's proposed posts in date order, each with its platform, day, picture
 * and reason, and a tick. One main button: **Use this plan**. Nothing is ordered or written
 * before that press (D81, D285).
 */

const emit = defineEmits(['go'])

const POLL_MS = 2000
const MOST_WAIT_MS = 120000

const social = useSocialStore()
const session = useSessionStore()
const id = useId()
const language = computed(() => session.user?.language ?? 'en')
const companyId = computed(() => social.companyId)

const problem = ref('')
const loadProblem = ref('')
const notice = ref('')
const stillPlanning = ref(false)
const pressing = ref(false)
const ticks = reactive({})

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

const plans = computed(() => social.plans?.plans ?? [])
/** A proposal waits for the owner; otherwise the plan in use. */
const plan = computed(
  () =>
    plans.value.find((each) => each.state === 'proposed') ??
    plans.value.find((each) => each.state === 'accepted') ??
    null,
)
const proposed = computed(() => plan.value?.state === 'proposed')
const inUse = computed(() => plans.value.find((each) => each.state === 'accepted') ?? null)
const posts = computed(() => inDayOrder(plan.value?.posts ?? []))
const planning = computed(() => social.plans?.planning === true)
const month = computed(() => (social.month ? monthLabel(social.month, language.value) : ''))

const ticked = computed(() => posts.value.filter((post) => ticks[post.id]).map((post) => post.id))
const clipsTicked = computed(
  () => posts.value.filter((post) => post.new_clip && ticks[post.id]).length,
)

watch(
  () => plan.value?.id,
  () => {
    for (const post of posts.value) ticks[post.id] ??= true
  },
  { immediate: true },
)

function wait(since) {
  stop()
  timer = setTimeout(async () => {
    try {
      const found = await social.loadPlans()
      if (!found.planning) return
    } catch (error) {
      problem.value = error.message
      return
    }
    if (Date.now() - since > MOST_WAIT_MS) {
      stillPlanning.value = true
      return
    }
    wait(since)
  }, POLL_MS)
}

async function load() {
  loadProblem.value = ''
  try {
    const found = await social.loadPlans()
    if (found.planning) wait(Date.now())
  } catch (error) {
    loadProblem.value = error.message
  }
}
onMounted(() => {
  if (social.plans) {
    if (planning.value) wait(Date.now())
  } else load()
})
watch(
  () => social.month,
  () => {
    if (planning.value) wait(Date.now())
  },
)

async function planTheMonth() {
  problem.value = notice.value = ''
  stillPlanning.value = false
  pressing.value = true
  try {
    const answer = await social.startPlan()
    if (!answer.started) notice.value = 'This month was planned today already. Here is that plan.'
    wait(Date.now())
  } catch (error) {
    problem.value = error.message
    if (error.code === 'no_settings') emit('go', 'settings')
  } finally {
    pressing.value = false
  }
}

async function usePlan() {
  if (!ticked.value.length || pressing.value) return
  problem.value = notice.value = ''
  pressing.value = true
  const clips = clipsTicked.value
  try {
    const kept = await social.accept(plan.value.id, ticked.value)
    const planned = kept.posts.filter((post) => post.state !== 'skipped').length
    notice.value = clips
      ? `Using this plan: ${planned} posts. The video team is asked for ${clips} short clips.`
      : `Using this plan: ${planned} posts.`
  } catch (error) {
    problem.value = error.message
    if (error.status === 409) await social.loadPlans().catch(() => {})
  } finally {
    pressing.value = false
  }
}

const pictureOf = (post) =>
  post.new_clip
    ? (post.material.source.file_ids[0] ?? null)
    : (post.clip_file_id ?? post.material.source.file_ids[0] ?? null)
const kindOf = (post) => (post.new_clip ? 'video' : post.material.kind)

const PROBLEM_WORDS = {
  no_material: 'There was nothing to post from yet: no finished work or product that may be used.',
  no_slots: 'No posts were wanted this month. Check the settings.',
}
</script>

<template>
  <div class="month-plan">
    <div class="top">
      <MonthPick @problem="(text) => (problem = text)" />
    </div>

    <LoadError
      v-if="loadProblem && !social.plans"
      :message="loadProblem"
      @retry="load"
    />
    <p
      v-else-if="!social.plans"
      class="muted"
    >
      Loading the plan...
    </p>

    <template v-else>
      <p
        v-if="planning && !stillPlanning"
        class="planning"
        role="status"
      >
        Zoya is planning…
      </p>
      <p
        v-else-if="stillPlanning"
        class="muted"
        role="status"
      >
        Zoya is still planning. Look again in a minute.
      </p>

      <div
        v-if="!plan && !planning"
        class="empty"
      >
        <h3>No plan for {{ month }} yet</h3>
        <p class="muted">
          Zoya plans the posts of the month from the work you allowed and your products. You
          decide what is used.
        </p>
      </div>

      <template v-if="plan">
        <div class="summary">
          <p>
            <span class="big">{{ posts.length }}</span>
            <span class="muted"> posts in this plan</span>
          </p>
          <p
            v-if="proposed"
            class="muted"
          >
            Zoya's plan for {{ month }}. Nothing is ordered or written before you use it.
          </p>
          <p
            v-else-if="plan.decided_at"
            class="muted"
          >
            In use since {{ formatDay(plan.decided_at.slice(0, 10)) }}.
          </p>
          <p
            v-if="proposed && inUse"
            class="muted"
          >
            The plan in use stays until you use this one.
          </p>
          <p
            v-if="plan.by_code"
            class="muted"
          >
            Zoya's answer did not fit, so this plan was made by the app's own rules.
          </p>
          <ul
            v-if="plan.goals.length"
            class="goals"
          >
            <li
              v-for="goal in plan.goals"
              :key="goal"
            >
              <Tag
                :value="goal"
                severity="secondary"
                rounded
              />
            </li>
          </ul>
        </div>

        <ol class="cards">
          <li
            v-for="post in posts"
            :key="post.id"
            class="card"
            :class="{ off: proposed ? !ticks[post.id] : post.state === 'skipped' }"
          >
            <PostPicture
              :company-id="companyId"
              :kind="kindOf(post)"
              :file-id="pictureOf(post)"
              :has-link="Boolean(post.material.source.link)"
              :label="post.material.title"
            />
            <div class="body">
              <p class="where">
                <strong>{{ post.platform_name }}</strong>
                <span class="muted"> · {{ post.format_label }}</span>
              </p>
              <p class="when">
                {{ dayLabel(post.day, language) }}, {{ post.at }}
              </p>
              <p
                v-if="post.new_clip"
                class="from"
              >
                New short clip from: <span data-own-words>{{ post.material.title }}</span>
              </p>
              <p
                v-else
                class="from"
              >
                From: <span data-own-words>{{ post.material.title }}</span>
              </p>
              <p class="muted line">
                {{ post.material.line }}
              </p>
              <p
                v-if="post.because.length"
                class="why"
              >
                <strong>Why:</strong> {{ post.because.join(' ') }}
              </p>
            </div>
            <div class="tick">
              <template v-if="proposed">
                <Checkbox
                  v-model="ticks[post.id]"
                  binary
                  :input-id="`${id}-${post.id}`"
                />
                <label :for="`${id}-${post.id}`">Use this post</label>
              </template>
              <Tag
                v-else
                :value="post.state_label"
                :severity="post.state === 'skipped' ? 'secondary' : 'info'"
                rounded
              />
            </div>
          </li>
        </ol>

        <details
          v-if="plan.problems.length || plan.facts.length"
          class="notes"
        >
          <summary>How Zoya planned</summary>
          <p
            v-if="plan.facts.length"
            class="muted"
          >
            What worked before:
          </p>
          <ul>
            <li
              v-for="fact in plan.facts"
              :key="fact"
            >
              {{ fact }}
            </li>
            <li
              v-for="line in plan.problems"
              :key="line"
              class="muted"
            >
              {{ PROBLEM_WORDS[line] ?? line }}
            </li>
          </ul>
        </details>
      </template>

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

      <div class="actions">
        <template v-if="proposed">
          <Button
            label="Use this plan"
            :disabled="!ticked.length || pressing"
            :loading="pressing"
            :aria-describedby="!ticked.length ? `${id}-why` : undefined"
            @click="usePlan"
          />
          <small
            v-if="!ticked.length"
            :id="`${id}-why`"
            class="muted"
          >Tick at least one post to use this plan.</small>
          <small
            v-else
            class="muted"
          >{{ ticked.length }} of {{ posts.length }} posts ticked.</small>
        </template>
        <Button
          v-else-if="!plan"
          label="Plan the month"
          :disabled="planning || pressing"
          :loading="pressing"
          @click="planTheMonth"
        />
        <Button
          v-else
          label="Plan the month again"
          severity="secondary"
          outlined
          :disabled="planning || pressing"
          @click="planTheMonth"
        />
      </div>
    </template>
  </div>
</template>

<style scoped>
.month-plan {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.top {
  display: flex;
  justify-content: flex-start;
}
p {
  margin: 0;
}
.planning {
  font-weight: 600;
}
.empty h3 {
  margin: 0 0 0.35rem;
  font-size: 1.1rem;
}
.summary {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
}
.big {
  display: inline-block;
  font-size: 2rem;
  font-weight: 700;
  line-height: 1.1;
}
.goals {
  list-style: none;
  margin: 0.25rem 0 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
}
.cards {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr));
  gap: 0.9rem;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 0.8rem;
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.75rem;
  background: var(--p-content-background, #fff);
}
.card.off {
  opacity: 0.55;
}
.body {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  flex: 1;
  overflow-wrap: anywhere;
}
.when {
  font-weight: 600;
}
.line {
  font-size: 0.85rem;
}
.why {
  font-size: 0.9rem;
}
.tick {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--p-content-border-color, #eee);
}
.tick label {
  cursor: pointer;
}
.notes summary {
  cursor: pointer;
  color: var(--p-text-muted-color);
}
.actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}
</style>
