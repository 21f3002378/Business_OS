<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, ref, watch } from 'vue'

import { getKinds, lookAtWritten } from '@/api/writing.js'
import UnderstoodCard from '@/components/writing/UnderstoodCard.vue'
import { newRequestId, today } from '@/lib/forms.js'
import { toPaise } from '@/lib/writing.js'

/**
 * The forms for what happened: seven kinds to tap, a few boxes each. They need no AI. What they
 * send is checked like a sentence: the same card is shown before anything is saved.
 */

const props = defineProps({
  companyId: { type: String, required: true },
})
const emit = defineEmits(['saved'])

const kinds = ref([])
const loadError = ref('')
const chosen = ref(null)
const values = ref({})
const lines = ref([{ name: '', quantity: '', unit: '', total: '' }])
const more = ref(false)
const error = ref('')
const busy = ref(false)
const card = ref(null)

watch(
  () => props.companyId,
  async (companyId) => {
    chosen.value = null
    card.value = null
    try {
      kinds.value = (await getKinds(companyId)).kinds
      loadError.value = ''
    } catch (e) {
      loadError.value = e.message
    }
  },
  { immediate: true },
)

const kind = computed(() => kinds.value.find((each) => each.key === chosen.value))
/** Three boxes at most; the rest is behind "More". */
const fields = computed(() => (kind.value?.fields ?? []).filter((field) => field.kind !== 'items'))
const hasItems = computed(() => kind.value?.fields.some((field) => field.kind === 'items'))
const shown = computed(() => (more.value ? fields.value : fields.value.slice(0, 3)))

function choose(key) {
  chosen.value = key
  values.value = {}
  lines.value = [{ name: '', quantity: '', unit: '', total: '' }]
  more.value = false
  error.value = ''
  card.value = null
}

/** What the page sends: the same shape as what Aditi reads out of a sentence. */
function dataOf() {
  const data = {}
  for (const field of fields.value) {
    const value = (values.value[field.name] ?? '').toString().trim()
    if (!value) continue
    if (field.kind === 'money') data[field.name] = toPaise(value)
    else if (field.name === 'paid') data.paid = value !== 'no'
    else data[field.name] = value
  }
  if (hasItems.value) {
    data.items = lines.value
      .filter((line) => line.name.trim() || line.quantity.trim())
      .map((line) => {
        const item = { name: line.name.trim(), quantity: line.quantity.trim() }
        if (line.unit) item.unit = line.unit
        if (line.total.trim()) item.total_minor = toPaise(line.total)
        return item
      })
  }
  return data
}

async function check() {
  if (busy.value || !kind.value) return
  busy.value = true
  error.value = ''
  try {
    const { cards } = await lookAtWritten(props.companyId, [
      { kind: kind.value.key, data: dataOf() },
    ])
    card.value = { group_id: newRequestId(), words: null, things: cards }
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

function saved(items) {
  emit('saved', items)
}

const UNITS = ['', 'pcs', 'kg', 'g', 'l', 'ml']
</script>

<template>
  <div
    v-if="kinds.length"
    class="forms"
  >
    <div
      class="kinds"
      role="group"
      aria-label="What happened"
    >
      <Button
        v-for="each in kinds"
        :key="each.key"
        type="button"
        :label="each.label"
        size="small"
        :severity="chosen === each.key ? 'primary' : 'secondary'"
        :outlined="chosen !== each.key"
        :aria-pressed="chosen === each.key"
        @click="choose(each.key)"
      />
    </div>

    <form
      v-if="kind && !card"
      class="form"
      @submit.prevent="check"
    >
      <div
        v-for="field in shown"
        :key="field.name"
        class="field"
      >
        <label :for="`w-${field.name}`">{{ field.label }}{{ field.kind === 'money' ? ' (₹)' : '' }}</label>
        <select
          v-if="field.kind === 'choice'"
          :id="`w-${field.name}`"
          v-model="values[field.name]"
        >
          <option value="">
            —
          </option>
          <option
            v-for="choice in field.choices"
            :key="choice"
            :value="choice"
          >
            {{ choice.replace('_', ' ') }}
          </option>
        </select>
        <input
          v-else
          :id="`w-${field.name}`"
          v-model="values[field.name]"
          :type="field.kind === 'date' ? 'date' : 'text'"
          :inputmode="field.kind === 'money' ? 'decimal' : undefined"
          :max="field.kind === 'date' ? today() : undefined"
          autocomplete="off"
        >
      </div>

      <div
        v-for="(line, at) in hasItems ? lines : []"
        :key="at"
        class="line"
      >
        <div class="field grow">
          <label :for="`w-name-${at}`">What</label>
          <input
            :id="`w-name-${at}`"
            v-model="line.name"
            autocomplete="off"
          >
        </div>
        <div class="field small">
          <label :for="`w-qty-${at}`">How many</label>
          <input
            :id="`w-qty-${at}`"
            v-model="line.quantity"
            inputmode="decimal"
            autocomplete="off"
          >
        </div>
        <div class="field small">
          <label :for="`w-unit-${at}`">Unit</label>
          <select
            :id="`w-unit-${at}`"
            v-model="line.unit"
          >
            <option
              v-for="unit in UNITS"
              :key="unit"
              :value="unit"
            >
              {{ unit || '—' }}
            </option>
          </select>
        </div>
        <div
          v-if="chosen === 'bought' || chosen === 'sold'"
          class="field small"
        >
          <label :for="`w-total-${at}`">All together (₹)</label>
          <input
            :id="`w-total-${at}`"
            v-model="line.total"
            inputmode="decimal"
            autocomplete="off"
          >
        </div>
      </div>
      <button
        v-if="hasItems && lines.length < 5"
        type="button"
        class="link-button"
        @click="lines.push({ name: '', quantity: '', unit: '', total: '' })"
      >
        Add another thing
      </button>
      <button
        v-if="!more && fields.length > shown.length"
        type="button"
        class="link-button"
        @click="more = true"
      >
        More
      </button>

      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <div>
        <Button
          type="submit"
          label="Check"
          :loading="busy"
        />
      </div>
    </form>

    <UnderstoodCard
      v-if="card"
      :company-id="companyId"
      :card="card"
      @saved="saved"
      @discard="card = null"
    />
  </div>
  <Message
    v-else-if="loadError"
    severity="warn"
  >
    {{ loadError }}
  </Message>
</template>

<style scoped>
.forms {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.kinds {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.line {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.grow {
  flex: 1 1 10rem;
}

.small {
  flex: 0 1 7rem;
}
</style>
