<script setup>
import { RouterLink } from 'vue-router'

import StateSign from '@/components/office/StateSign.vue'
import { portrait } from '@/lib/figures.js'

/** The same people room by room, for a phone and for everybody who prefers a list. */

defineProps({
  /** @type {import('vue').PropType<{ id: string, name: string, number: object | null,
   *    desks: { member: object, state?: string, words: string, label: string }[] }[]>} */
  rooms: { type: Array, required: true },
  looks: { type: Object, required: true },
  chosenId: { type: String, default: null },
  /** The title of a catalog item that is picked: then a room press puts it there (S45-10). */
  picking: { type: String, default: null },
})

const emit = defineEmits(['select', 'room'])
</script>

<template>
  <div class="office-list">
    <section
      v-for="room in rooms"
      :key="room.id"
      :aria-label="room.name"
    >
      <header>
        <h2>{{ room.name }}</h2>
        <span
          v-if="room.number"
          class="muted"
        >{{ room.number.value }} {{ room.number.label }}</span>
        <button
          type="button"
          class="link-button"
          :class="{ 'put-here': picking }"
          :aria-label="picking ? `Put ${picking} in ${room.name}` : undefined"
          @click="emit('room', room.id)"
        >
          {{ picking ? 'Put it here' : 'Conversations' }}
        </button>
      </header>
      <ul>
        <li
          v-for="desk in room.desks"
          :key="desk.member.id"
        >
          <button
            type="button"
            class="row"
            :class="desk.state && `is-${desk.state}`"
            :data-member-id="desk.member.id"
            :aria-label="desk.label"
            :aria-pressed="desk.member.id === chosenId"
            @click="emit('select', desk.member.id)"
          >
            <!-- eslint-disable-next-line vue/no-v-html -- drawn from fixed colours -->
            <span v-html="portrait(looks[desk.member.id], 40)" />
            <span class="who">
              <b>{{ desk.member.display_name }}</b>
              <i :class="{ human: desk.member.kind === 'human' }">{{ desk.member.kind === 'ai' ? 'AI' : 'Person' }}</i>
              <small>{{ desk.member.title }}</small>
            </span>
            <span class="doing">
              <StateSign :state="desk.state" />
              <span>{{ desk.words }}</span>
            </span>
          </button>
          <RouterLink
            v-if="desk.member.may_open_desk !== false"
            class="link-button to-desk"
            :to="`/office/employee/${desk.member.id}`"
          >
            Open the desk
          </RouterLink>
        </li>
        <li
          v-if="!room.desks.length"
          class="empty muted"
        >
          Nobody works here yet.
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.office-list {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  max-width: 47rem;
  margin: 0 auto;
}

header {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0.75rem;
  padding: 0 0.375rem 0.375rem;
}

header .link-button {
  margin-left: auto;
  font-size: 0.875rem;
}

header .link-button.put-here {
  padding: 0.375rem 0.75rem;
  border-radius: 9px;
  background: var(--p-primary-700);
  color: #fff;
  font-weight: 600;
}

ul {
  margin: 0;
  padding: 0;
  overflow: hidden;
  border-radius: 14px;
  background: var(--p-content-background);
  list-style: none;
}

.row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  width: 100%;
  padding: 0.625rem 0.875rem;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.to-desk {
  display: inline-block;
  padding: 0 0.875rem 0.625rem 4.125rem;
  font-size: 0.8125rem;
}

.row:hover {
  background: var(--p-surface-50);
}

.row.is-waits_for_you,
.row.is-needs_help {
  background: var(--p-amber-50);
}

.who {
  flex: 1;
  min-width: 0;
}

.who i {
  margin-left: 0.375rem;
  padding: 1px 5px;
  border-radius: 5px;
  background: var(--p-primary-100);
  color: var(--p-primary-800);
  font-size: 0.6875rem;
  font-style: normal;
  font-weight: 750;
}

.who i.human {
  background: #fbe6d2;
  color: #8a4b1c;
}

small {
  display: block;
  color: var(--p-text-muted-color);
}

.doing {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.375rem;
  max-width: 45%;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
  text-align: right;
}

.empty {
  padding: 0.75rem 1rem;
}
</style>
