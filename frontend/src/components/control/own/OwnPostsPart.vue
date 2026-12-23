<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Tag from 'primevue/tag'
import { ref, useId, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { removePost } from '@/api/posts.js'
import { useOwnPostsStore } from '@/stores/ownPosts.js'

/**
 * **Your own posts** on the Team page (S47-09): each with its state, its test line and **Open**,
 * and one button **Make your own post**. A post that is held can be taken away here, as every
 * other post on the Team page. Owner only (the Team page shows it only to the owner).
 *
 * Props: `companyId`. Emits `changed` after a post was taken away.
 */

const props = defineProps({
  companyId: { type: String, required: true },
})
const emit = defineEmits(['changed'])

const own = useOwnPostsStore()
const id = useId()
const problem = ref('')
const taking = ref('')
const busy = ref(false)

async function load() {
  problem.value = ''
  try {
    await own.loadList(props.companyId)
  } catch (e) {
    problem.value = e.message
  }
}
watch(() => props.companyId, (companyId) => companyId && load(), { immediate: true })

const severity = (post) =>
  post.state === 'draft' ? 'secondary' : post.state === 'retired' ? 'contrast' : 'success'

async function takeAway(post) {
  if (busy.value) return
  busy.value = true
  problem.value = ''
  try {
    await removePost(props.companyId, post.key)
    taking.value = ''
    await load()
    emit('changed')
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section
    class="panel own-posts"
    :aria-labelledby="id"
  >
    <div class="top">
      <div>
        <h2 :id="id">
          Your own posts
        </h2>
        <p class="muted">
          A post of your own, made from kinds of work we tested. It works only after your examples pass.
        </p>
      </div>
      <Button
        as="router-link"
        :to="{ name: 'own-post' }"
        label="Make your own post"
      />
    </div>

    <Message
      v-if="problem"
      severity="warn"
      :closable="false"
    >
      {{ problem }}
    </Message>
    <ul
      v-else-if="own.posts?.length"
      class="list"
    >
      <li
        v-for="post in own.posts"
        :key="post.key"
        :data-own-post="post.key"
      >
        <div class="line">
          <strong data-own-words>{{ post.title }}</strong>
          <Tag
            :value="post.state_label"
            :severity="severity(post)"
          />
        </div>
        <p class="muted small">
          {{ post.exam_line }}
        </p>
        <p
          v-if="post.holder"
          class="muted small"
        >
          {{ post.holder === 'ai' ? 'AI employee' : 'A person' }}: {{ post.holder_name }}
        </p>
        <div class="buttons">
          <RouterLink
            :to="{ name: 'own-post', params: { key: post.key } }"
            class="link-button"
          >
            Open
          </RouterLink>
          <template v-if="post.holder">
            <Button
              v-if="taking !== post.key"
              label="Take away"
              text
              size="small"
              severity="secondary"
              @click="taking = post.key"
            />
            <template v-else>
              <span>Take {{ post.holder_name }} away? Work that is open is cancelled.</span>
              <Button
                label="Yes, take away"
                size="small"
                severity="danger"
                :loading="busy"
                @click="takeAway(post)"
              />
              <Button
                label="No"
                size="small"
                severity="secondary"
                text
                @click="taking = ''"
              />
            </template>
          </template>
        </div>
      </li>
    </ul>
    <p
      v-else-if="own.posts"
      class="muted"
    >
      None yet.
    </p>
  </section>
</template>

<style scoped>
.own-posts {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0.75rem;
}

.top h2 {
  margin: 0;
  font-size: 1.125rem;
}

.list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.list li {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.625rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.line {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.small {
  font-size: 0.875rem;
}
</style>
