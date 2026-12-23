<script setup>
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, ref, useId, watch } from 'vue'

import { addAiPost, listPosts, markPerson } from '@/api/posts.js'
import { onPhone } from '@/lib/catalogPick.js'
import { useOrgStore } from '@/stores/org.js'

/**
 * One post of the catalog as a card (S45-10): what it does, AI or person, its exam, credits a
 * month, and the room it goes into. "Add" is the same press as on the Team page.
 */

const props = defineProps({
  companyId: { type: String, required: true },
  /** The post to show; null: the card is closed. */
  postKey: { type: String, default: null },
  /** Where it was put in the office: { kind: 'room', id, name } or { kind: 'floor' }. */
  target: { type: Object, default: null },
  /** A proposal of the weekly look that this card answers (S45-06). */
  proposalId: { type: String, default: null },
})
const emit = defineEmits(['close', 'added'])

const id = useId()
const org = useOrgStore()

const post = ref(null)
const loading = ref(false)
const problem = ref('')
const saving = ref(false)
const added = ref(null)
const byPerson = ref(false)
const personName = ref('')

const canBeAi = computed(() => Boolean(post.value && !post.value.person_only && post.value.offered_as_ai !== false))
const asPerson = computed(() => !canBeAi.value || byPerson.value)

async function load() {
  problem.value = ''
  loading.value = true
  try {
    const { posts } = await listPosts(props.companyId)
    post.value = posts.find(({ key }) => key === props.postKey) ?? null
    if (!post.value) problem.value = 'This post is not in the catalog.'
  } catch (error) {
    problem.value = error.message
  } finally {
    loading.value = false
  }
}

watch(
  () => props.postKey,
  (key) => {
    post.value = null
    added.value = null
    byPerson.value = false
    personName.value = ''
    if (key) load()
  },
  { immediate: true },
)

const visible = computed({
  get: () => Boolean(props.postKey),
  set: (open) => {
    if (!open) emit('close')
  },
})
const position = computed(() => (onPhone() ? 'bottom' : 'center'))

/** The department of a post is fixed by code (D60); the room it was put on is only shown. */
const roomNote = computed(() => {
  if (!post.value) return ''
  const room = (org.graph?.departments ?? []).find(({ key }) => key === post.value.department)
  if (!room) return 'It gets a room of its own when you add it.'
  const dropped = props.target?.kind === 'room' ? props.target : null
  if (dropped && dropped.id !== room.id) return `This post works in ${room.name}, not in ${dropped.name}.`
  return `Goes into the ${room.name} room.`
})

const ready = computed(
  () => post.value && !post.value.holder && (!asPerson.value || personName.value.trim()),
)

async function add() {
  if (saving.value || added.value || !ready.value) return
  saving.value = true
  problem.value = ''
  try {
    const proposal = props.proposalId || undefined
    const result = asPerson.value
      ? await markPerson(props.companyId, post.value.key, personName.value.trim(), proposal)
      : await addAiPost(props.companyId, post.value.key, undefined, proposal)
    added.value = result?.holder_name || post.value.name || post.value.title
    org.load(props.companyId, { force: true })
    emit('added', post.value.key)
  } catch (error) {
    problem.value = error.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :position="position"
    :header="post?.title ?? 'Post'"
    :close-button-props="{ 'aria-label': 'Close the post card' }"
    class="catalog-card"
    :style="{ width: 'min(30rem, 100vw)' }"
  >
    <p
      v-if="loading && !post"
      class="muted"
    >
      Loading the post...
    </p>
    <template v-else-if="post">
      <p class="who">
        <span
          class="badge"
          :class="{ person: asPerson }"
        >{{ asPerson ? 'Person' : 'AI' }}</span>
        <span class="muted">{{ roomNote }}</span>
      </p>
      <p class="does">
        {{ post.does }}
      </p>

      <p
        v-if="added"
        class="done"
        role="status"
      >
        Added: {{ added }}.
      </p>
      <template v-else>
        <div
          v-if="!asPerson"
          class="credits"
        >
          <b>{{ post.credits_a_month ?? 0 }}</b>
          <span>credits a month, about</span>
          <small class="muted">Plus the work you ask for.</small>
        </div>
        <ul
          v-if="post.tested?.length && !asPerson"
          class="tested"
        >
          <li
            v-for="(line, at) in post.tested"
            :key="at"
          >
            {{ line }}
          </li>
        </ul>
        <p
          v-if="!post.person_only && post.offered_as_ai === false"
          class="muted"
        >
          For a person until its exam is passed.
        </p>
        <p
          v-if="post.holder"
          class="muted"
        >
          This post is held already.
        </p>
        <div
          v-if="asPerson && !post.holder"
          class="name"
        >
          <label :for="`${id}-name`">Their name</label>
          <InputText
            :id="`${id}-name`"
            v-model="personName"
            maxlength="120"
            autocomplete="off"
          />
        </div>
        <div class="buttons">
          <Button
            label="Add"
            :disabled="!ready"
            :loading="saving"
            @click="add"
          />
          <Button
            v-if="canBeAi && !post.holder"
            :label="byPerson ? 'An AI employee does this' : 'A person does this'"
            severity="secondary"
            text
            @click="byPerson = !byPerson"
          />
        </div>
      </template>
    </template>
    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>
  </Dialog>
</template>

<style scoped>
.who {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
  margin: 0;
}

.does {
  margin: 0.75rem 0 1rem;
  font-size: 1.05rem;
  line-height: 1.5;
}

.badge {
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  background: var(--p-primary-50);
  color: var(--p-primary-700);
  font-size: 0.8rem;
  font-weight: 600;
}

.badge.person {
  background: var(--p-surface-100);
  color: var(--p-text-muted-color);
}

.credits {
  display: grid;
  gap: 0.1rem;
  padding: 0.875rem 1rem;
  border-radius: 12px;
  background: var(--p-surface-50);
}

.credits b {
  font-size: 2rem;
  line-height: 1.1;
}

.tested {
  margin: 0.75rem 0 0;
  padding-left: 1.1rem;
  font-size: 0.875rem;
}

.name {
  display: grid;
  gap: 0.25rem;
  margin-top: 0.75rem;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 1rem;
}

.done {
  font-size: 1.1rem;
  font-weight: 600;
}
</style>
