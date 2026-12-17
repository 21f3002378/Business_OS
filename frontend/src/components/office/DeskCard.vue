<script setup>
import Button from 'primevue/button'
import { computed } from 'vue'

import StateSign from '@/components/office/StateSign.vue'
import { portrait } from '@/lib/figures.js'
import { formatMoment } from '@/lib/format.js'
import { nowSentence } from '@/lib/live.js'

/** What happens at one desk now, in a small card next to it (decision D98). */

const props = defineProps({
  member: { type: Object, required: true },
  look: { type: Object, required: true },
  /** @type {import('vue').PropType<import('@/api/live.js').MemberNow>} none for a person */
  now: { type: Object, default: undefined },
  nameOf: { type: Function, required: true },
})

const emit = defineEmits(['close', 'conversation', 'more'])

/** The work that the conversation is about: what goes on, or else what was done last. */
const talkAbout = computed(() => props.now?.task_id ?? props.now?.last?.task_id ?? null)
const face = computed(() => portrait(props.look))
</script>

<template>
  <section
    class="desk-card"
    :class="now && `is-${now.state}`"
    :aria-label="`${member.display_name}, ${member.title}`"
    @keydown.esc.stop="emit('close')"
  >
    <header>
      <!-- eslint-disable-next-line vue/no-v-html -- drawn by lib/figures.js from fixed colours -->
      <span v-html="face" />
      <span class="heading">
        <b>{{ member.display_name }}</b>
        <small>{{ member.title }} · {{ member.kind === 'ai' ? 'AI employee' : 'Person' }}</small>
      </span>
      <button
        type="button"
        class="close"
        aria-label="Close this card"
        @click="emit('close')"
      >
        ×
      </button>
    </header>

    <p
      v-if="!now"
      class="now"
    >
      BusinessOS does not know what people are doing.
    </p>
    <template v-else>
      <p class="now">
        <StateSign :state="now.state" />
        {{ nowSentence(now, nameOf) }}
      </p>
      <dl>
        <template v-if="now.given_by_id">
          <dt>Asked by</dt>
          <dd>{{ nameOf(now.given_by_id) }}</dd>
        </template>
        <template v-if="now.waits_for_ids.length">
          <dt>Waits for</dt>
          <dd>{{ now.waits_for_ids.map(nameOf).join(', ') }}</dd>
        </template>
        <template v-if="now.more">
          <dt>Also open</dt>
          <dd>{{ now.more }} more</dd>
        </template>
        <template v-if="now.last">
          <dt>Last done</dt>
          <dd>
            {{ now.last.headline ?? now.last.title }}
            <small>{{ formatMoment(now.last.finished_at) }}</small>
          </dd>
        </template>
        <template v-if="now.next">
          <dt>Comes next</dt>
          <dd>
            {{ now.next.label }}
            <small v-if="now.next.starts_at">{{ formatMoment(now.next.starts_at) }}</small>
          </dd>
        </template>
      </dl>
    </template>

    <footer>
      <Button
        v-if="talkAbout"
        label="Show the conversation"
        size="small"
        @click="emit('conversation', talkAbout)"
      />
      <Button
        label="More"
        size="small"
        severity="secondary"
        outlined
        @click="emit('more')"
      />
    </footer>
  </section>
</template>

<style scoped>
.desk-card {
  width: 19.5rem;
  padding: 1rem;
  border-radius: 16px;
  background: var(--p-content-background);
  box-shadow: 0 14px 44px rgb(11 42 30 / 26%);
  cursor: default;
}

.desk-card.is-waits_for_you {
  box-shadow:
    0 0 0 2.5px var(--p-amber-400),
    0 14px 44px rgb(11 42 30 / 26%);
}

header {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.heading {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
}

.heading b {
  font-size: 1.125rem;
}

small {
  color: var(--p-text-muted-color);
}

.close {
  width: 2.25rem;
  height: 2.25rem;
  border: 0;
  border-radius: 50%;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
}

.close:hover {
  background: var(--p-surface-100);
}

.now {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0.75rem 0 0.625rem;
  padding: 0.5rem 0.75rem;
  border-radius: 10px;
  background: var(--p-surface-100);
  font-weight: 600;
}

.is-waits_for_you .now {
  background: var(--p-amber-100);
}

dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.25rem 0.75rem;
  margin: 0;
  font-size: 0.875rem;
}

dt {
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
  overflow-wrap: anywhere;
}

footer {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.875rem;
}
</style>
