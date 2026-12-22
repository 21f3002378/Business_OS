<script setup>
import Button from 'primevue/button'
import { computed, onBeforeUnmount, ref } from 'vue'

import { contentUrl } from '@/api/media.js'
import { shotPictureUrl } from '@/api/video.js'

/** What the owner sees of a video told by a narrated voice: the voice, the lines of the script
 * with their seconds, the picture each line shows. Lines and voice change only while the script
 * waits; nothing here approves anything. */

const props = defineProps({
  told: { type: Object, required: true },
  companyId: { type: String, required: true },
  orderId: { type: String, required: true },
  busy: { type: Boolean, default: false },
})
const emit = defineEmits(['edit-line', 'choose-voice'])

const editing = ref(null)
const draft = ref('')
const audio = ref(null)
const playing = ref(null)
let stopAt = null

const chosen = computed(() => props.told.chosen ?? '')
const hasVoice = computed(() => Boolean(props.told.narration_file_id))
const voiceUrl = computed(() =>
  hasVoice.value ? contentUrl(props.companyId, props.told.narration_file_id) : '',
)

function change(event) {
  emit('choose-voice', event.target.value || null)
}

function edit(line) {
  editing.value = line.id
  draft.value = line.text
}

function save() {
  emit('edit-line', editing.value, draft.value.trim())
  editing.value = null
}

function play(line) {
  if (!audio.value || line.start == null) return
  playing.value = line.id
  stopAt = line.end
  audio.value.currentTime = line.start
  audio.value.play?.()
}

function tick() {
  if (stopAt != null && audio.value && audio.value.currentTime >= stopAt) {
    audio.value.pause()
    stopAt = null
    playing.value = null
  }
}

onBeforeUnmount(() => audio.value?.pause?.())
</script>

<template>
  <div class="told">
    <h3>The script</h3>
    <p class="muted">
      <template v-if="told.mode === 'copy'">
        The voice is a copy of a voice that agreed.
      </template>
      <template v-else-if="told.mode === 'standard'">
        The voice is a standard AI voice.
      </template>
      <template v-else>
        The client records the voice.
      </template>
      <template v-if="told.engine">
        Made with {{ told.engine }}.
      </template>
    </p>

    <template v-if="told.may_edit">
      <label for="told-voice">Whose voice</label>
      <select
        id="told-voice"
        :value="chosen"
        :disabled="busy"
        @change="change"
      >
        <option
          v-for="option in told.options"
          :key="option.consent_id ?? 'standard'"
          :value="option.consent_id ?? ''"
        >
          {{ option.label }}
        </option>
      </select>
    </template>

    <audio
      v-if="hasVoice"
      ref="audio"
      :src="voiceUrl"
      preload="metadata"
      @timeupdate="tick"
    />

    <ol class="lines">
      <li
        v-for="line in told.lines"
        :key="line.id"
      >
        <template v-if="editing === line.id">
          <input
            v-model="draft"
            :aria-label="`Line ${line.id}`"
            maxlength="400"
          >
          <Button
            label="Save the line"
            severity="secondary"
            :disabled="busy || !draft.trim()"
            @click="save"
          />
        </template>
        <template v-else>
          <span>{{ line.text }}</span>
          <span class="muted">{{ line.seconds }} s</span>
          <Button
            v-if="hasVoice && line.start != null"
            :label="playing === line.id ? 'Playing' : 'Play'"
            severity="secondary"
            :aria-label="`Play line ${line.id}`"
            @click="play(line)"
          />
          <Button
            v-if="told.may_edit"
            label="Edit"
            severity="secondary"
            :aria-label="`Edit line ${line.id}`"
            @click="edit(line)"
          />
        </template>
        <span
          v-if="line.shots.length"
          class="shots"
        >
          <img
            v-for="shot in line.shots"
            :key="shot.id"
            :src="shotPictureUrl(companyId, orderId, shot.id)"
            :alt="`${shot.kind} ${shot.id}`"
            width="96"
            loading="lazy"
          >
        </span>
      </li>
    </ol>
    <p
      v-if="told.lines.some((line) => line.shots.length)"
      class="muted"
    >
      The pictures were chosen {{ told.picked_by_model ? 'by Naina, who looked at them' : 'by code, in order' }}.
    </p>
  </div>
</template>

<style scoped>
.lines { display: grid; gap: 0.75rem; padding-left: 1.25rem; }
.lines li { display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }
.shots { display: flex; gap: 0.25rem; flex-basis: 100%; }
.shots img { border-radius: 4px; height: auto; }
select, input { max-width: 100%; }
</style>
