<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Tag from 'primevue/tag'
import { computed, ref, useId } from 'vue'

import CopyText from '@/components/common/CopyText.vue'
import { dayLabel } from '@/lib/social.js'
import { useSessionStore } from '@/stores/session.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * One post of the week's pack: its file (or the delivered work's link), each text with **Copy**,
 * and the owner's presses: **I posted it** (with an optional link), **Not this one**, **Write
 * again** and, for a product, **Show the price**. The app posts nothing (D103).
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/social.js').PackPost>} */
  post: { type: Object, required: true },
})

const social = useSocialStore()
const session = useSessionStore()
const id = useId()
const language = computed(() => session.user?.language ?? 'en')

const CAN_POST = ['written', 'ready']
const OPEN = ['planned', 'waiting_for_clip', 'written', 'ready']

const file = computed(() => props.post.files?.[0] ?? null)
const texts = computed(() => Object.entries(props.post.texts ?? {}))
const canPost = computed(() => CAN_POST.includes(props.post.state))
const open = computed(() => OPEN.includes(props.post.state))
const isProduct = computed(() => props.post.material?.source?.type === 'item')
const SEVERITY = { ready: 'success', posted: 'secondary', skipped: 'secondary' }
const severity = computed(() => SEVERITY[props.post.state] ?? 'info')

const busy = ref(false)
const problem = ref('')
const notice = ref('')
const marking = ref(false)
const link = ref('')
const leaving = ref(false)

async function run(work) {
  busy.value = true
  problem.value = notice.value = ''
  try {
    await work()
  } catch (error) {
    problem.value = error.fields?.[0]?.message ?? error.message
  } finally {
    busy.value = false
  }
}

const markPosted = () =>
  run(async () => {
    await social.posted(props.post.id, link.value.trim() || null)
    marking.value = false
  })

const leaveOut = () =>
  run(async () => {
    await social.skip(props.post.id)
    leaving.value = false
  })

const again = () =>
  run(async () => {
    const asked = await social.writeAgain(props.post.id)
    notice.value = asked ? 'Nikhil writes the texts again.' : 'Nikhil is writing them already.'
  })

const price = (value) => run(() => social.showPrice(props.post.id, value))
</script>

<template>
  <article
    class="post-card"
    :class="post.state"
  >
    <header>
      <div>
        <p>
          <strong>{{ post.platform_name }}</strong>
          <span class="muted"> · {{ post.format_label }}</span>
        </p>
        <p class="when">
          {{ dayLabel(post.day, language) }}, {{ post.at }}
        </p>
      </div>
      <Tag
        :value="post.state_label"
        :severity="severity"
        rounded
      />
    </header>

    <div class="file">
      <img
        v-if="file && file.kind === 'picture'"
        :src="file.content_url"
        :alt="post.material.title"
        loading="lazy"
      >
      <video
        v-else-if="file && file.kind === 'video'"
        :src="file.content_url"
        :aria-label="post.material.title"
        preload="none"
        controls
        playsinline
      />
      <a
        v-else-if="post.link"
        :href="post.link"
        target="_blank"
        rel="noopener noreferrer"
        class="link-button"
      >Open the delivered work</a>
      <p
        v-else
        class="muted empty"
      >
        No file yet
      </p>
    </div>
    <a
      v-if="file"
      :href="file.content_url"
      download
      class="muted small"
    >Download the file</a>

    <p class="from">
      From: <span data-own-words>{{ post.material.title }}</span>
    </p>
    <p
      v-if="post.note"
      class="note"
      role="status"
    >
      {{ post.note }}
    </p>

    <p
      v-if="post.writing"
      class="muted"
      role="status"
    >
      Nikhil is writing the texts…
    </p>
    <p
      v-else-if="!texts.length && open"
      class="muted"
    >
      No texts yet. Nikhil writes them for the week's pack.
    </p>
    <div
      v-if="texts.length"
      class="texts"
    >
      <div
        v-for="[label, text] in texts"
        :key="label"
        class="text"
      >
        <h4>{{ label }}</h4>
        <CopyText
          :text="text"
          :what="label"
          then="Now paste it into your post."
        />
      </div>
      <p
        v-if="post.texts_plain"
        class="muted small"
      >
        These are the app's plain texts: Nikhil's did not keep to the rules.
      </p>
    </div>

    <p
      v-if="post.state === 'posted'"
      class="muted"
    >
      You posted it.
      <a
        v-if="post.posted_link"
        :href="post.posted_link"
        target="_blank"
        rel="noopener noreferrer"
      >Open your post</a>
    </p>

    <div
      v-if="isProduct && open"
      class="price"
    >
      <Checkbox
        :model-value="post.show_price"
        binary
        :disabled="busy || post.writing"
        :input-id="`${id}-price`"
        @update:model-value="price"
      />
      <label :for="`${id}-price`">Show the price</label>
    </div>

    <form
      v-if="marking"
      class="mark"
      @submit.prevent="markPosted"
    >
      <label :for="`${id}-link`">The link of your post, if you like</label>
      <InputText
        :id="`${id}-link`"
        v-model="link"
        type="url"
        maxlength="300"
        placeholder="https://"
        fluid
      />
      <div class="buttons">
        <Button
          type="submit"
          label="Mark as posted"
          size="small"
          :loading="busy"
        />
        <Button
          type="button"
          label="Back"
          severity="secondary"
          text
          size="small"
          :disabled="busy"
          @click="marking = false"
        />
      </div>
    </form>
    <div
      v-else-if="leaving"
      class="buttons"
    >
      <span>Leave this post out?</span>
      <Button
        label="Yes, leave it out"
        severity="danger"
        size="small"
        :loading="busy"
        @click="leaveOut"
      />
      <Button
        label="No"
        severity="secondary"
        text
        size="small"
        :disabled="busy"
        @click="leaving = false"
      />
    </div>
    <div
      v-else-if="open"
      class="buttons"
    >
      <Button
        v-if="canPost"
        label="I posted it"
        size="small"
        :disabled="busy"
        @click="marking = true"
      />
      <Button
        v-if="texts.length || canPost"
        label="Write again"
        severity="secondary"
        text
        size="small"
        :disabled="busy || post.writing"
        @click="again"
      />
      <Button
        label="Not this one"
        severity="secondary"
        text
        size="small"
        :disabled="busy"
        @click="leaving = true"
      />
    </div>

    <p
      v-if="problem"
      class="error"
      role="alert"
    >
      {{ problem }}
    </p>
    <p
      v-else-if="notice"
      class="muted"
      role="status"
    >
      {{ notice }}
    </p>
  </article>
</template>

<style scoped>
.post-card {
  display: flex;
  flex-direction: column;
  gap: 0.7rem;
  padding: 1rem;
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.75rem;
  background: var(--p-content-background, #fff);
  overflow-wrap: anywhere;
}
.post-card.skipped {
  opacity: 0.55;
}
p {
  margin: 0;
}
header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 0.75rem;
}
.when {
  font-weight: 600;
}
.file {
  border-radius: 0.6rem;
  overflow: hidden;
  background: var(--p-surface-100, #f1f1f1);
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 5rem;
}
.file img,
.file video {
  display: block;
  width: 100%;
  max-height: 22rem;
  object-fit: contain;
  background: #000;
}
.file .link-button {
  margin: 1.5rem;
}
.empty {
  padding: 1.5rem;
}
.small {
  font-size: 0.85rem;
}
.note {
  padding: 0.5rem 0.75rem;
  border-radius: 0.5rem;
  background: var(--p-amber-50, #fffbeb);
  color: var(--p-amber-800, #92400e);
}
.texts {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.text h4 {
  margin: 0 0 0.25rem;
  font-size: 0.85rem;
  color: var(--p-text-muted-color);
}
.price {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.mark {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
.error {
  color: var(--p-red-600, #c0392b);
}
</style>
