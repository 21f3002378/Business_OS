<script setup>
import Button from 'primevue/button'
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { addNote, dropCard } from '@/api/talk.js'
import ListenButton from '@/components/common/ListenButton.vue'
import PeopleCard from '@/components/talk/PeopleCard.vue'
import TeamCard from '@/components/talk/TeamCard.vue'
import UnderstoodCard from '@/components/writing/UnderstoodCard.vue'

/** One thing that was said. The head's words are shown as text, never as HTML. */

const props = defineProps({
  companyId: { type: String, required: true },
  message: { type: Object, required: true },
  isSample: { type: Boolean, required: true },
  /** Only the newest answer can be read aloud and has its buttons. */
  latest: { type: Boolean, default: false },
  /** A button was pressed and the work is being asked for. */
  busy: { type: Boolean, default: false },
  /** In the talk with somebody else: the name of the head, to pass a line on to. */
  tellName: { type: String, default: '' },
})

const emit = defineEmits(['offer', 'follow', 'tell'])

const mine = computed(() => props.message.by === 'owner')

/** "Not right" was pressed: the card goes away, also the next time. Nothing was saved. */
const dropped = ref(Boolean(props.message.card_dropped))
function discard() {
  dropped.value = true
  dropCard(props.companyId, props.message.id).catch(() => {})
}
const kept = ref('')
const saving = ref(false)
async function keep() {
  saving.value = true
  try {
    await addNote(props.companyId, props.message.remember)
    kept.value = 'Saved. You see it under Notes.'
  } catch (e) {
    kept.value = e.message
  } finally {
    saving.value = false
  }
}

const sentences = () => [
  { lang: props.message.language === 'hi' ? 'hi-IN' : 'en-IN', text: props.message.text },
]
</script>

<template>
  <li
    class="message"
    :class="mine ? 'mine' : 'theirs'"
  >
    <p class="said">
      <span class="who">{{ mine ? 'You: ' : 'Answer: ' }}</span><span :data-own-words="mine || null">{{ message.text }}</span>
    </p>
    <p
      v-if="tellName"
      class="tell"
    >
      <button
        type="button"
        class="link-button"
        @click="emit('tell')"
      >
        Tell {{ tellName }}
      </button>
    </p>
    <p
      v-if="message.unknown"
      class="unknown"
    >
      Not known: {{ message.unknown }}
    </p>
    <template v-if="!mine">
      <UnderstoodCard
        v-if="message.card && !dropped"
        :company-id="companyId"
        :card="message.card"
        @discard="discard"
      />
      <PeopleCard
        v-if="message.people_card && !dropped"
        :company-id="companyId"
        :card="message.people_card"
        @discard="discard"
      />
      <TeamCard
        v-if="message.team_card && !dropped"
        :company-id="companyId"
        :card="message.team_card"
        @discard="discard"
      />
      <p
        v-if="message.looked_at.length"
        class="looked muted"
      >
        {{ message.looked_at.join(' · ') }}
      </p>
      <p
        v-if="message.sources.length"
        class="sources"
      >
        <span class="muted">Check it:</span>
        <RouterLink
          v-for="source in message.sources"
          :key="source.to"
          :to="source.to"
          class="link-button"
          @click="emit('follow')"
        >
          {{ source.label }}
        </RouterLink>
      </p>
      <div
        v-if="message.offers.length"
        class="buttons"
      >
        <Button
          v-for="offer in message.offers"
          :key="offer.key"
          type="button"
          :label="offer.label"
          size="small"
          :loading="busy"
          @click="emit('offer', offer)"
        />
      </div>
      <div
        v-if="message.remember"
        class="remember"
      >
        <span>Keep in mind: “{{ message.remember }}”</span>
        <span
          v-if="kept"
          role="status"
          class="muted"
        >{{ kept }}</span>
        <Button
          v-else
          type="button"
          label="Save this note"
          severity="secondary"
          outlined
          size="small"
          :loading="saving"
          @click="keep"
        />
      </div>
      <ListenButton
        v-if="latest"
        :sentences="sentences"
        :is-sample="isSample"
      />
    </template>
  </li>
</template>

<style scoped>
.message {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  max-width: 92%;
  padding: 0.625rem 0.75rem;
  border-radius: 0.875rem;
}

.mine {
  align-self: flex-end;
  background: var(--p-primary-50);
}

.theirs {
  align-self: flex-start;
  border: 1px solid var(--p-content-border-color);
}

.said {
  white-space: pre-line;
  overflow-wrap: anywhere;
}

/* For a screen reader: who says it is shown by the side and the colour */
.who {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.unknown,
.looked {
  font-size: 0.8125rem;
}

.sources {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 0.75rem;
  font-size: 0.875rem;
}

.remember {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.875rem;
}
</style>
