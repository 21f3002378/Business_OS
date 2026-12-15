<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import { ref, watch } from 'vue'

import { addNote, deleteNote, getNotes } from '@/api/talk.js'

/** Everything that is kept in mind, on one page, to add to and to delete. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const notes = ref(null)
const text = ref('')
const error = ref('')

async function load() {
  const companyId = props.companyId
  try {
    const found = await getNotes(companyId)
    if (companyId === props.companyId) notes.value = found.notes
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.companyId, load, { immediate: true })

async function act(work) {
  error.value = ''
  try {
    await work()
    await load()
  } catch (e) {
    error.value = e.message
  }
}

const add = () =>
  act(async () => {
    if (!text.value.trim()) return
    await addNote(props.companyId, text.value)
    text.value = ''
  })
</script>

<template>
  <div class="notes">
    <p class="muted">
      What should be kept in mind, for example “My wax seller is closed on Sundays”.
    </p>
    <form
      class="row"
      @submit.prevent="add"
    >
      <InputText
        v-model="text"
        maxlength="300"
        aria-label="A new note"
      />
      <Button
        type="submit"
        label="Add"
        :disabled="!text.trim()"
      />
    </form>
    <p
      v-if="error"
      role="alert"
    >
      {{ error }}
    </p>
    <p
      v-if="notes && !notes.length"
      class="muted"
    >
      There are no notes yet.
    </p>
    <ul v-else>
      <li
        v-for="note in notes"
        :key="note.id"
      >
        <span>{{ note.text }}</span>
        <Button
          type="button"
          label="Delete"
          severity="secondary"
          text
          size="small"
          :aria-label="`Delete the note: ${note.text}`"
          @click="act(() => deleteNote(companyId, note.id))"
        />
      </li>
    </ul>
  </div>
</template>

<style scoped>
.notes {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.row {
  display: flex;
  gap: 0.5rem;
}

.row input {
  flex: 1;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.375rem 0;
  border-top: 1px solid var(--p-content-border-color);
}
</style>
