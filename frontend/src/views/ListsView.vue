<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { askForList, getLists } from '@/api/lists.js'
import LoadError from '@/components/common/LoadError.vue'
import { useSessionStore } from '@/stores/session.js'

/** The lists of the company, and the owner's box to ask for another one. */

const session = useSessionStore()
const lists = ref(null)
const failed = ref('')
const words = ref('')
const sending = ref(false)
const asked = ref(false)
const error = ref('')
const noMaker = ref(false)

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId) return
  failed.value = ''
  try {
    const found = await getLists(companyId)
    if (companyId === session.currentCompanyId) lists.value = found.lists
  } catch (e) {
    failed.value = e.message
  }
}
watch(() => session.currentCompanyId, load, { immediate: true })

async function ask() {
  if (sending.value || words.value.trim().length < 3) return
  sending.value = true
  error.value = ''
  noMaker.value = false
  asked.value = false
  try {
    await askForList(session.currentCompanyId, words.value.trim())
    words.value = ''
    asked.value = true
  } catch (e) {
    error.value = e.message
    noMaker.value = e.status === 409
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section class="page page-narrow lists">
    <header>
      <h1>Lists</h1>
      <p class="muted">
        Simple lists for what you keep track of: vendors, repairs, visits.
      </p>
    </header>

    <form
      v-if="session.isOwner"
      class="panel ask"
      @submit.prevent="ask"
    >
      <label for="ask-for-list">Ask for a new list</label>
      <Textarea
        id="ask-for-list"
        v-model="words"
        rows="2"
        maxlength="1000"
        auto-resize
        placeholder="A list of my vendors with phone and the date of the next visit"
      />
      <div>
        <Button
          type="submit"
          label="Ask for it"
          :loading="sending"
          :disabled="words.trim().length < 3"
        />
      </div>
      <Message
        v-if="asked"
        severity="success"
      >
        It is being prepared. You will see it on Home, and nothing is made before your yes.
      </Message>
      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
        <RouterLink
          v-if="noMaker"
          :to="{ name: 'team' }"
        >
          Open the team
        </RouterLink>
      </Message>
    </form>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="lists && !lists.length"
      class="muted"
    >
      There is no list yet.
    </p>
    <ul
      v-else-if="lists"
      class="all"
    >
      <li
        v-for="list in lists"
        :key="list.id"
      >
        <RouterLink
          class="panel"
          :to="`/lists/${list.id}`"
        >
          <b data-own-words>{{ list.name }}</b>
          <span
            v-if="list.purpose"
            class="muted"
            data-own-words
          >{{ list.purpose }}</span>
        </RouterLink>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.lists {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  box-sizing: border-box;
  width: 100%;
}
header h1,
header p {
  margin: 0;
}
.ask {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  padding: 1rem;
}
.ask label {
  font-weight: 600;
}
.all {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
.all a {
  display: flex;
  flex-direction: column;
  gap: 0.125rem;
  padding: 0.75rem 1rem;
  color: inherit;
  text-decoration: none;
}
</style>
