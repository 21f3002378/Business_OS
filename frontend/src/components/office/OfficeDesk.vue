<script setup>
import StateSign from '@/components/office/StateSign.vue'

/**
 * The name and the state above one desk. It is the button for the employee: the figure below
 * it is part of the drawing.
 */

defineProps({
  member: { type: Object, required: true },
  /** A state of the live status; undefined for a person, who has none. */
  state: { type: String, default: undefined },
  /** The few words above the desk. */
  words: { type: String, default: '' },
  /** The whole sentence, for screen readers. */
  label: { type: String, required: true },
  chosen: { type: Boolean, default: false },
})
</script>

<template>
  <button
    type="button"
    class="tag"
    :class="[
      state && `is-${state}`,
      { 'is-chosen': chosen, 'is-head': member.kind === 'ai' && !member.reports_to_id },
    ]"
    :data-member-id="member.id"
    :aria-label="label"
    :aria-pressed="chosen"
  >
    <span class="who">
      <StateSign :state="state" />
      <b>{{ member.display_name }}</b>
      <i :class="{ human: member.kind === 'human' }">{{ member.kind === 'ai' ? 'AI' : 'Person' }}</i>
    </span>
    <span
      v-if="words"
      class="say"
    >{{ words }}</span>
  </button>
</template>
