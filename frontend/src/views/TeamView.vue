<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref, watch } from 'vue'

import { addAiPost, listPosts, markPerson, removePost } from '@/api/posts.js'
import LoadError from '@/components/LoadError.vue'
import { useSessionStore } from '@/stores/session.js'

/** The team as posts: every post is held by an AI employee, by a person, or by nobody (D124). */

const session = useSessionStore()
/** @type {import('vue').Ref<import('@/api/posts.js').Post[] | null>} */
const posts = ref(null)
const error = ref('')
const problem = ref('')
const busy = ref('')
/** The post whose name is being asked, and what the person is called. */
const asking = ref('')
const personName = ref('')
const taking = ref('')

async function load() {
  try {
    posts.value = (await listPosts(session.currentCompanyId)).posts
    error.value = ''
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
  <section class="page page-narrow">
    <header>
      <h1>Team</h1>
      <p class="muted">
        Only the CEO is always there. Every other post is yours to add, give to a person who already does
        it, or take away.
      </p>
    </header>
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
        v-for="post in posts"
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
            v-else
            class="muted"
          >Nobody yet</span>
        </div>
        <p>{{ post.does }}</p>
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
            :disabled="Boolean(busy)"
            @click="addAi(post)"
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
.posts {
  display: grid;
  gap: 1rem;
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
