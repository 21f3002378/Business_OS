<script setup>
import Button from 'primevue/button'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

/** What the owner sees of a talk of several people: who speaks, the cameras, the show notes and
 * the short clips that the talk asked for. Names can change only while the plan waits. */

const props = defineProps({
  talk: { type: Object, required: true },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['rename'])

const HOW = {
  tracks: "Found from the loudness of each person's sound file.",
  engine: 'Found by the speech engine.',
  'local engine': 'Found by the speaker engine on this machine.',
  'one voice': 'Not told apart: one voice.',
}

const names = ref({})
watch(
  () => props.talk.speakers,
  (found) => {
    names.value = Object.fromEntries(found.map((each) => [each.key, each.name]))
  },
  { immediate: true },
)

const changed = computed(() =>
  props.talk.speakers.some((each) => names.value[each.key] !== each.name),
)
const percent = (share) => `${Math.round(share * 100)}%`
</script>

<template>
  <div class="talk">
    <template v-if="talk.speakers.length">
      <h3>Who speaks</h3>
      <p class="muted">
        {{ HOW[talk.how] ?? talk.how }}
        <span v-if="talk.overlap_seconds">Two spoke at once for {{ talk.overlap_seconds.toFixed(1) }} s.</span>
      </p>
      <ul class="speakers">
        <li
          v-for="speaker in talk.speakers"
          :key="speaker.key"
        >
          <input
            v-if="talk.may_swap"
            v-model="names[speaker.key]"
            :aria-label="`Name of ${speaker.name}`"
            maxlength="40"
          >
          <strong v-else>{{ speaker.name }}</strong>
          <span class="muted">{{ percent(speaker.share) }}</span>
        </li>
      </ul>
      <Button
        v-if="talk.may_swap && changed"
        label="Save the names"
        severity="secondary"
        :disabled="busy"
        @click="emit('rename', { ...names })"
      />
    </template>

    <template v-if="talk.cameras.length">
      <h3>Cameras</h3>
      <ul class="cameras">
        <li
          v-for="camera in talk.cameras"
          :key="camera.file_id"
        >
          <strong>{{ camera.who || 'Not said who' }}</strong>
          <span class="muted">
            {{ camera.in_step ? 'in step with the sound' : 'not in step, so it is not used' }}
          </span>
        </li>
      </ul>
    </template>
    <p
      v-else-if="talk.sound_only"
      class="muted"
    >
      Sound only: the video is one picture with the chapter titles.
    </p>

    <template v-if="talk.notes">
      <h3>Show notes</h3>
      <p>{{ talk.notes.summary }}</p>
      <ul>
        <li
          v-for="point in talk.notes.points"
          :key="point"
        >
          {{ point }}
        </li>
      </ul>
    </template>

    <p v-if="talk.clip_order_id">
      Short clips from this talk are made in their own order.
      <RouterLink :to="{ name: 'clients' }">
        Open Clients
      </RouterLink>
    </p>
  </div>
</template>

<style scoped>
.talk {
  display: grid;
  gap: 0.5rem;
}

.speakers,
.cameras {
  display: grid;
  gap: 0.35rem;
  padding-left: 1.25rem;
}
</style>
