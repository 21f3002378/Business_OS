<script setup>
import Message from 'primevue/message'
import ProgressBar from 'primevue/progressbar'
import { onMounted, ref } from 'vue'

import { changeRole, contentUrl, listMedia, uploadFile } from '@/api/media.js'

/** The video, sound and pictures of an order: drop them, see how far they are, say what each is. */

const props = defineProps({
  companyId: { type: String, required: true },
  orderId: { type: String, required: true },
})

const ROLE_WORDS = {
  unknown: 'Not said yet',
  main: 'Main talk',
  extra: 'Extra shots',
  music: 'Music',
  voice: 'Voice-over',
  track: "One person's sound",
  camera: 'A camera',
  logo: 'Logo',
  other: 'Other',
}

/** @type {import('vue').Ref<import('@/api/media.js').MediaFile[]>} */
const files = ref([])
const roles = ref(Object.keys(ROLE_WORDS))
const sending = ref(/** @type {{ name: string, fraction: number, error: string | null }[]} */ ([]))
const loadError = ref('')
const input = ref(null)
const over = ref(false)

async function load() {
  try {
    const found = await listMedia(props.companyId, 'order', props.orderId)
    files.value = found.files
    roles.value = found.roles
  } catch (error) {
    loadError.value = error.message
  }
}

onMounted(load)

/** @param {FileList | File[]} chosen */
async function add(chosen) {
  for (const file of Array.from(chosen)) {
    const line = { name: file.name, fraction: 0, error: null }
    sending.value.push(line)
    const shown = sending.value[sending.value.length - 1]
    try {
      await uploadFile(props.companyId, file, {
        ownerType: 'order',
        ownerId: props.orderId,
        onProgress: (fraction) => {
          shown.fraction = fraction
        },
      })
      sending.value = sending.value.filter((each) => each !== shown)
    } catch (error) {
      shown.error = `${error.message} Choose the file again to go on from where it stopped.`
    }
  }
  await load()
}

function dropped(event) {
  over.value = false
  add(event.dataTransfer.files)
}

const NEEDS_WHO = ['track', 'camera']

/** @param {import('@/api/media.js').MediaFile} file @param {string} who */
function setWho(file, who) {
  file.who = who
  return setRole(file, file.role)
}

async function setRole(file, role) {
  try {
    Object.assign(file, await changeRole(
        props.companyId,
        file.id,
        role,
        ...(NEEDS_WHO.includes(role) ? [file.who ?? ''] : []),
      ))
  } catch (error) {
    loadError.value = error.message
  }
}

const size = (bytes) =>
  bytes >= 1024 ** 3
    ? `${(bytes / 1024 ** 3).toFixed(1)} GB`
    : `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`

function length(seconds) {
  if (!seconds) return ''
  const whole = Math.round(seconds)
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`
}

const KINDS = { video: 'Video', audio: 'Sound', picture: 'Picture' }

/** @param {import('@/api/media.js').MediaFile} file */
function describe(file) {
  const parts = [KINDS[file.kind], length(file.duration), file.shape, size(file.size)]
  return parts.filter(Boolean).join(' · ')
}
</script>

<template>
  <section
    class="files"
    aria-label="Files of this order"
  >
    <Message
      v-if="loadError"
      severity="warn"
    >
      {{ loadError }}
    </Message>

    <div
      class="drop"
      :class="{ over }"
      @dragover.prevent="over = true"
      @dragleave="over = false"
      @drop.prevent="dropped"
    >
      <p>Drop video, sound, music or a logo here.</p>
      <button
        type="button"
        class="link-button"
        @click="input.click()"
      >
        Or choose files
      </button>
      <input
        ref="input"
        type="file"
        multiple
        hidden
        accept="video/*,audio/*,image/*"
        @change="add($event.target.files)"
      >
    </div>

    <ul class="sending">
      <li
        v-for="line in sending"
        :key="line.name"
      >
        <span>{{ line.name }}</span>
        <ProgressBar
          :value="Math.round(line.fraction * 100)"
          :show-value="false"
        />
        <small
          v-if="line.error"
          class="problem"
        >{{ line.error }}</small>
      </li>
    </ul>

    <ul class="list">
      <li
        v-for="file in files"
        :key="file.id"
      >
        <div>
          <strong>{{ file.name }}</strong>
          <small class="muted">{{ describe(file) }}</small>
        </div>
        <label>
          <span class="muted">What is it?</span>
          <select
            :value="file.role"
            @change="setRole(file, $event.target.value)"
          >
            <option
              v-for="role in roles"
              :key="role"
              :value="role"
            >
              {{ ROLE_WORDS[role] ?? role }}
            </option>
          </select>
        </label>
        <label v-if="NEEDS_WHO.includes(file.role)">
          <span class="muted">Who? (write wide for a wide shot)</span>
          <input
            :value="file.who ?? ''"
            maxlength="40"
            @change="setWho(file, $event.target.value)"
          >
        </label>
        <a
          :href="contentUrl(companyId, file.id)"
          target="_blank"
          rel="noopener"
        >Open</a>
      </li>
    </ul>
    <p
      v-if="!files.length && !sending.length"
      class="muted"
    >
      No files yet.
    </p>
  </section>
</template>

<style scoped>
.files {
  display: flex;
  flex-direction: column;
  gap: 0.8rem;
}

.drop {
  border: 2px dashed var(--p-surface-300, #cbd5e1);
  border-radius: 12px;
  padding: 1.2rem;
  text-align: center;
}

.drop.over {
  border-color: var(--p-primary-color, #10b981);
  background: var(--p-primary-50, #ecfdf5);
}

.drop p {
  margin: 0 0 0.4rem;
}

ul {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}

.list li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.6rem;
}

.list div {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.list label {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.problem {
  color: var(--p-red-600, #dc2626);
}

.sending li {
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
</style>
