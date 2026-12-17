<script setup>
import { computed, ref, watch } from 'vue'

import { listWritten, undoWritten } from '@/api/writing.js'
import { useStreamStore } from '@/stores/live.js'
import { useOverviewStore } from '@/stores/overview.js'

/** What was written down lately, newest first, with the undone ones struck through. */

const props = defineProps({
  companyId: { type: String, required: true },
  most: { type: Number, default: 5 },
})

const stream = useStreamStore()
const overview = useOverviewStore()
const items = ref([])
const error = ref('')

async function load() {
  try {
    items.value = (await listWritten(props.companyId)).items
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.companyId, load, { immediate: true })
watch(
  () => stream.change,
  (change) => {
    if (!change.what.length || change.what.includes('written')) load()
  },
)
defineExpose({ load })

const shown = computed(() => items.value.slice(0, props.most))
const undoing = ref(null)
const because = ref('')
const busy = ref(false)

async function undo(item) {
  if (busy.value || !because.value.trim()) return
  busy.value = true
  try {
    await undoWritten(props.companyId, item.id, because.value.trim())
    undoing.value = null
    overview.load(props.companyId)
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="written">
    <p
      v-if="error"
      class="problem"
    >
      {{ error }}
    </p>
    <p
      v-else-if="!shown.length"
      class="muted"
    >
      Nothing written down yet.
    </p>
    <ul v-else>
      <li
        v-for="item in shown"
        :key="item.id"
      >
        <span :class="{ undone: item.undone }">{{ item.card }}</span>
        <span
          v-if="item.undone"
          class="muted"
        > Taken back: {{ item.undone_because }}</span>
        <button
          v-else-if="undoing !== item.id"
          type="button"
          class="link-button"
          @click="((undoing = item.id), (because = ''))"
        >
          Undo
        </button>
        <form
          v-else
          class="why"
          @submit.prevent="undo(item)"
        >
          <label :for="`why-${item.id}`">Why?</label>
          <input
            :id="`why-${item.id}`"
            v-model="because"
            maxlength="200"
            autocomplete="off"
          >
          <button
            type="submit"
            class="link-button"
            :disabled="busy || !because.trim()"
          >
            Take it back
          </button>
          <button
            type="button"
            class="link-button"
            @click="undoing = null"
          >
            Keep it
          </button>
        </form>
      </li>
    </ul>
  </div>
</template>

<style scoped>
ul {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.undone {
  text-decoration: line-through;
}

.problem {
  color: var(--p-red-600);
}

.why {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
