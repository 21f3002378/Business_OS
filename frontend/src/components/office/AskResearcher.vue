<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { onBeforeUnmount, ref, watch } from 'vue'

import { addAiPost, listPosts } from '@/api/posts.js'
import { answerOfTask, askVikram } from '@/api/research.js'

/**
 * "Not sure what you need? Ask Vikram, the Researcher." (S45-08). He answers from our research
 * notes; each catalog team he names has "Show the team", which the catalog panel opens.
 */

const props = defineProps({
  companyId: { type: String, required: true },
})
const emit = defineEmits(['show-team'])

const POST = 'researcher'
const POLL_MS = 2000
const MOST_WAIT_MS = 120000

// null while loading; then the post as the catalog shows it, or false when it is not offered
const post = ref(null)
const question = ref('')
const working = ref(false)
const stillWorking = ref(false)
const answer = ref(null)
const problem = ref('')

let timer = null
const stop = () => clearTimeout(timer)
onBeforeUnmount(stop)

async function load() {
  problem.value = ''
  try {
    const { posts } = await listPosts(props.companyId)
    post.value = posts.find((each) => each.key === POST) || false
  } catch (error) {
    problem.value = error.message
  }
}

watch(
  () => props.companyId,
  (id) => {
    if (id) load()
  },
  { immediate: true },
)

async function addVikram() {
  problem.value = ''
  try {
    await addAiPost(props.companyId, POST)
    await load()
  } catch (error) {
    problem.value = error.message
  }
}

function wait(taskId, since) {
  stop()
  timer = setTimeout(async () => {
    try {
      const found = await answerOfTask(props.companyId, taskId)
      if (found.state !== 'working') {
        answer.value = found
        working.value = false
        return
      }
    } catch (error) {
      problem.value = error.message
      working.value = false
      return
    }
    if (Date.now() - since > MOST_WAIT_MS) {
      working.value = false
      stillWorking.value = true
      return
    }
    wait(taskId, since)
  }, POLL_MS)
}

async function ask() {
  const text = question.value.trim()
  if (text.length < 3 || working.value) return
  problem.value = ''
  answer.value = null
  stillWorking.value = false
  working.value = true
  try {
    const { task_id: taskId } = await askVikram(props.companyId, text)
    wait(taskId, Date.now())
  } catch (error) {
    working.value = false
    problem.value = error.message
  }
}
</script>

<template>
  <section
    class="ask-researcher"
    aria-labelledby="ask-researcher-title"
  >
    <h3 id="ask-researcher-title">
      Not sure what you need? Ask Vikram, the Researcher.
    </h3>
    <template v-if="post && post.holder === 'ai'">
      <form
        class="ask"
        @submit.prevent="ask"
      >
        <InputText
          v-model="question"
          placeholder="Which teams does a video studio need?"
          aria-label="Your question for Vikram"
          maxlength="300"
          :disabled="working"
        />
        <Button
          type="submit"
          label="Ask"
          :loading="working"
          :disabled="working || question.trim().length < 3"
        />
      </form>
      <p
        v-if="working"
        class="muted"
        role="status"
      >
        Vikram is reading the research notes…
      </p>
      <p
        v-else-if="stillWorking"
        class="muted"
        role="status"
      >
        Vikram is still at it. Look again in a minute.
      </p>
      <div
        v-else-if="answer"
        class="answer"
        role="status"
      >
        <template v-if="answer.state === 'answered'">
          <p
            v-for="(line, index) in answer.lines"
            :key="index"
            class="line"
          >
            {{ line }}
          </p>
          <p class="muted small">
            From our research notes.
          </p>
          <ul
            v-if="answer.teams.length"
            class="teams"
          >
            <li
              v-for="team in answer.teams"
              :key="team.key"
            >
              <span>{{ team.title }}</span>
              <Button
                label="Show the team"
                severity="secondary"
                size="small"
                @click="emit('show-team', team.key)"
              />
            </li>
          </ul>
        </template>
        <p v-else-if="answer.state === 'not_known'">
          Vikram has no notes on this yet. It is on the list of wishes.
        </p>
        <p v-else>
          {{ answer.reason || 'Vikram could not answer this.' }}
        </p>
      </div>
    </template>
    <div
      v-else-if="post"
      class="add"
    >
      <p>Vikram tells you which teams a business like yours usually needs, from our research notes.</p>
      <p
        v-if="post.offered_as_ai === false"
        class="muted"
      >
        For a person until its exam is passed.
      </p>
      <Button
        label="Add Vikram"
        :disabled="post.offered_as_ai === false || Boolean(post.holder)"
        @click="addVikram"
      />
    </div>
    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>
  </section>
</template>

<style scoped>
.ask-researcher {
  display: grid;
  gap: 0.5rem;
}

h3 {
  margin: 0;
  font-size: 1rem;
}

.ask {
  display: flex;
  gap: 0.5rem;
}

.ask :deep(input) {
  flex: 1;
  min-width: 0;
}

.line {
  margin: 0.25rem 0;
  font-size: 1.05rem;
  line-height: 1.5;
}

.teams {
  display: grid;
  gap: 0.4rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.teams li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.small {
  font-size: 0.85rem;
}
</style>
