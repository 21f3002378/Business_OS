<script setup>
import Button from 'primevue/button'
import { computed, useId } from 'vue'

import { formatCount } from '@/lib/format.js'

/**
 * One card of the weekly look (S45-06): the title in large calm type, why (code's sentences,
 * each with its number), the credits a month, and one main button. "Not now" and "Later" are
 * quiet. Nothing changes before the owner's press (D81).
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/management.js').Proposal>} */
  proposal: { type: Object, required: true },
  /** The press that is running: 'do', 'not_now', 'later' or ''. */
  busy: { type: String, default: '' },
})
defineEmits(['do', 'not-now', 'later'])

const id = useId()
const shown = (value) => (typeof value === 'number' ? formatCount(value) : String(value ?? '—'))
const value = computed(() => props.proposal.value)
const credits = computed(() => props.proposal.credits_a_month)
</script>

<template>
  <article
    class="proposal"
    :class="{ later: proposal.later }"
    :aria-labelledby="`${id}-title`"
  >
    <p
      v-if="proposal.later"
      class="aside muted"
    >
      Put aside for later
    </p>
    <h3
      :id="`${id}-title`"
      class="title"
    >
      {{ proposal.title }}
    </h3>

    <dl
      v-if="credits || value"
      class="tiles"
    >
      <div
        v-if="credits"
        class="tile"
      >
        <dt>credits a month, about</dt>
        <dd class="big">
          {{ formatCount(credits) }}
        </dd>
      </div>
      <template v-if="value">
        <div class="tile">
          <dt>Now</dt>
          <dd class="big">
            {{ shown(value.before) }}
          </dd>
        </div>
        <div class="tile">
          <dt>After</dt>
          <dd class="big">
            {{ shown(value.after) }}
          </dd>
        </div>
      </template>
    </dl>

    <div
      v-if="proposal.reasons.length"
      class="why"
    >
      <p class="why-label">
        Why:
      </p>
      <ul>
        <li
          v-for="(reason, at) in proposal.reasons"
          :key="at"
        >
          {{ reason }}
        </li>
      </ul>
    </div>
    <p
      v-if="proposal.by_code"
      class="muted small"
    >
      Chosen by code from the week's facts.
    </p>

    <div class="buttons">
      <Button
        :label="proposal.button"
        class="main"
        :loading="busy === 'do'"
        :disabled="Boolean(busy) && busy !== 'do'"
        @click="$emit('do')"
      />
      <Button
        label="Not now"
        text
        severity="secondary"
        :loading="busy === 'not_now'"
        :disabled="Boolean(busy) && busy !== 'not_now'"
        @click="$emit('not-now')"
      />
      <Button
        v-if="!proposal.later"
        label="Later"
        text
        severity="secondary"
        :loading="busy === 'later'"
        :disabled="Boolean(busy) && busy !== 'later'"
        @click="$emit('later')"
      />
    </div>
  </article>
</template>

<style scoped>
.proposal {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  padding: 1.125rem 1.25rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 14px;
  background: var(--p-content-background);
}

.proposal.later {
  background: var(--p-surface-50);
}

.aside {
  margin: 0;
  font-size: 0.8rem;
}

.title {
  margin: 0;
  font-size: 1.3rem;
  font-weight: 600;
  line-height: 1.3;
  overflow-wrap: anywhere;
}

.tiles {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin: 0;
}

.tile {
  display: flex;
  flex-direction: column-reverse;
  min-width: 7rem;
  padding: 0.75rem 1rem;
  border-radius: 12px;
  background: var(--p-surface-50);
}

.tile dt {
  color: var(--p-text-muted-color);
  font-size: 0.85rem;
}

.big {
  margin: 0;
  font-size: 2rem;
  font-weight: 600;
  line-height: 1.1;
}

.why-label {
  margin: 0 0 0.25rem;
  font-weight: 600;
}

.why ul {
  display: grid;
  gap: 0.25rem;
  margin: 0;
  padding-left: 1.1rem;
}

.small {
  margin: 0;
  font-size: 0.85rem;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
}

@media (max-width: 480px) {
  .buttons .main {
    flex-basis: 100%;
  }
}
</style>
