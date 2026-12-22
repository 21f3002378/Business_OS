<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import * as filesApi from '@/api/files.js'
import LoadError from '@/components/common/LoadError.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** What the company knows: the owner's files, and for each whether the AI may read it. */

const MOST_BYTES = 2 * 1024 * 1024

const session = useSessionStore()
const org = useOrgStore()
const files = ref(null)
const failed = ref('')
const error = ref('')
const busy = ref(false)
/** The id of the file whose "Delete" was pressed once */
const sure = ref(null)
const picker = ref(null)

const departments = computed(() => org.graph?.departments ?? [])

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId) return
  failed.value = ''
  org.load(companyId)
  try {
    const found = await filesApi.getFiles(companyId)
    if (companyId === session.currentCompanyId) files.value = found.files
  } catch (e) {
    failed.value = e.message
  }
}
watch(() => session.currentCompanyId, load, { immediate: true })

function base64Of(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',')[1] ?? '')
    reader.onerror = () => reject(new Error('The file could not be read. Try again.'))
    reader.readAsDataURL(file)
  })
}

async function upload(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file || busy.value) return
  error.value = ''
  if (file.size > MOST_BYTES) {
    error.value = 'The file is larger than 2 MB. Choose a smaller one.'
    return
  }
  busy.value = true
  try {
    await filesApi.addFile(session.currentCompanyId, file.name, await base64Of(file))
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function change(file, body) {
  error.value = ''
  try {
    const saved = await filesApi.changeFile(session.currentCompanyId, file.id, body)
    Object.assign(file, saved)
  } catch (e) {
    error.value = e.message
    await load()
  }
}

async function remove(file) {
  if (sure.value !== file.id) {
    sure.value = file.id
    return
  }
  error.value = ''
  try {
    await filesApi.deleteFile(session.currentCompanyId, file.id)
    sure.value = null
    await load()
  } catch (e) {
    error.value = e.message
  }
}

const sizeOf = (bytes) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`
</script>

<template>
  <section class="page page-narrow files">
    <header>
      <h1>Files</h1>
      <p class="muted">
        Price lists, rules of your shop, how you do things. You decide for each file whether the AI
        may read it to answer you.
      </p>
    </header>

    <div>
      <input
        ref="picker"
        type="file"
        accept=".pdf,.txt,.md,.csv"
        hidden
        data-picker
        @change="upload"
      >
      <Button
        label="Add a file"
        :loading="busy"
        @click="picker.click()"
      />
      <p class="muted small">
        PDF, TXT, MD or CSV, at most 2 MB. A photo or a scan cannot be read.
      </p>
    </div>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="files && !files.length"
      class="muted"
    >
      There is no file yet.
    </p>
    <ul
      v-else-if="files"
      class="all"
    >
      <li
        v-for="file in files"
        :key="file.id"
        class="panel"
      >
        <p class="name">
          <b data-own-words>{{ file.name }}</b>
          <span class="muted">{{ sizeOf(file.size) }}</span>
        </p>
        <label class="switch">
          <input
            type="checkbox"
            :checked="file.ai_may_read"
            @change="change(file, { ai_may_read: $event.target.checked })"
          >
          The AI may read this
        </label>
        <label class="department">
          <span class="muted">Department</span>
          <select
            :value="file.department_key ?? ''"
            @change="change(file, { department_key: $event.target.value || null })"
          >
            <option value="">The whole company</option>
            <option
              v-for="department in departments"
              :key="department.key"
              :value="department.key"
            >
              {{ department.name }}
            </option>
          </select>
        </label>
        <p
          v-if="sure === file.id"
          class="problem"
          role="alert"
        >
          The file is deleted for good. It cannot be brought back.
        </p>
        <div class="buttons">
          <a
            class="link-button"
            :href="filesApi.downloadUrl(session.currentCompanyId, file.id)"
            download
          >Download</a>
          <button
            type="button"
            class="link-button"
            @click="remove(file)"
          >
            {{ sure === file.id ? 'Yes, delete it' : 'Delete' }}
          </button>
          <button
            v-if="sure === file.id"
            type="button"
            class="link-button"
            @click="sure = null"
          >
            Keep it
          </button>
        </div>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.files {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  box-sizing: border-box;
  width: 100%;
}
header h1,
header p {
  margin: 0;
}
.small {
  margin: 0.375rem 0 0;
  font-size: 0.8125rem;
}
.all {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
.all li {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  padding: 0.75rem 1rem;
}
.all p {
  margin: 0;
}
.name {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem 0.75rem;
  overflow-wrap: anywhere;
}
.switch {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-weight: 600;
}
.switch input {
  width: 1.25rem;
  height: 1.25rem;
  accent-color: var(--p-primary-color);
}
.department {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-size: 0.875rem;
}
.department select {
  padding: 0.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
  background: var(--p-content-background);
  font: inherit;
}
.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
}
</style>
