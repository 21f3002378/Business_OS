<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { ref } from 'vue'

import { fileAsText } from '@/api/analysis.js'
import { useSocialStore } from '@/stores/social.js'

/**
 * **Add an export** of YouTube, Instagram or LinkedIn (CSV or Excel): look at what was read, then
 * **Save**. Code reads the rows and works out what worked, with no AI (D290).
 */

defineProps({
  /** How to get each platform's export */
  hints: { type: Array, default: () => [] },
})

const emit = defineEmits(['saved'])

const social = useSocialStore()

const picked = ref(null)
const look = ref(null)
const problem = ref('')
const busy = ref(false)

async function seeSheet(sheet) {
  look.value = await social.lookAtExport({ ...picked.value, sheet })
}

async function pick(event) {
  const [file] = event.target.files
  event.target.value = ''
  if (!file) return
  problem.value = ''
  look.value = null
  busy.value = true
  try {
    picked.value = { file_name: file.name, content_base64: await fileAsText(file) }
    await seeSheet(null)
  } catch (error) {
    picked.value = null
    problem.value = error.message
  } finally {
    busy.value = false
  }
}

async function changeSheet(sheet) {
  busy.value = true
  problem.value = ''
  try {
    await seeSheet(sheet)
  } catch (error) {
    problem.value = error.message
  } finally {
    busy.value = false
  }
}

async function save() {
  busy.value = true
  problem.value = ''
  try {
    const kept = await social.saveExport({ ...picked.value, sheet: look.value.sheet })
    picked.value = look.value = null
    emit('saved', kept)
  } catch (error) {
    problem.value = error.message
  } finally {
    busy.value = false
  }
}

function cancel() {
  picked.value = look.value = null
  problem.value = ''
}
</script>

<template>
  <div class="export-upload">
    <ul
      v-if="hints.length"
      class="hints"
    >
      <li
        v-for="hint in hints"
        :key="hint"
        class="muted"
      >
        {{ hint }}
      </li>
    </ul>
    <label
      v-if="!look"
      class="upload"
    >
      <input
        type="file"
        accept=".csv,.xlsx"
        aria-label="Add an export"
        :disabled="busy"
        @change="pick"
      >
      <span class="link-button">Add an export</span>
    </label>
    <p
      v-if="busy && !look"
      class="muted"
      role="status"
    >
      Reading the file...
    </p>
    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>

    <div
      v-if="look"
      class="look"
    >
      <p>
        <strong>An export of {{ look.platform_name }}</strong>
        <span class="muted"> · {{ look.row_count }} rows</span>
      </p>
      <label v-if="look.sheet_names.length > 1">
        Sheet
        <Select
          :model-value="look.sheet"
          :options="look.sheet_names"
          aria-label="Sheet"
          @update:model-value="changeSheet"
        />
      </label>
      <div
        class="box"
        tabindex="0"
        aria-label="The first rows"
      >
        <table>
          <thead>
            <tr>
              <th
                v-for="column in look.columns"
                :key="column.key"
                scope="col"
              >
                {{ column.label }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(row, at) in look.rows.slice(0, 5)"
              :key="at"
            >
              <td
                v-for="(value, c) in row"
                :key="c"
                data-own-words
              >
                {{ value }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <Message
        v-for="line in look.problems"
        :key="line"
        severity="warn"
        :closable="false"
      >
        {{ line }}
      </Message>
      <div class="buttons">
        <Button
          label="Save"
          :loading="busy"
          @click="save"
        />
        <Button
          label="Back"
          severity="secondary"
          text
          :disabled="busy"
          @click="cancel"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.export-upload {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
p {
  margin: 0;
}
.hints {
  margin: 0;
  padding-left: 1.1rem;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.upload {
  position: relative;
  align-self: flex-start;
}
.upload input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
}
.upload input:focus-visible + .link-button {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.upload .link-button {
  cursor: pointer;
}
.look {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.look label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}
.box {
  overflow: auto;
  max-height: 12rem;
  max-width: 100%;
}
.box th,
.box td {
  padding: 0.25rem 0.6rem;
  white-space: nowrap;
  text-align: left;
  font-size: 0.85rem;
}
.buttons {
  display: flex;
  gap: 0.5rem;
}
</style>
