<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import { computed, reactive, ref, useId, watch } from 'vue'

import { priceFor } from '@/lib/clientWork.js'

/** The owner ticks what goes into the quote, so nobody has to read the client's text. */

const props = defineProps({
  items: {
    type: /** @type {import('vue').PropType<import('@/api/clientWork.js').PriceItem[]>} */ (Array),
    required: true,
  },
  currency: { type: String, required: true },
  sending: { type: Boolean, default: false },
})

const emit = defineEmits(['choose', 'back'])

const id = useId()
/** @type {Record<string, { ticked: boolean, quantity: number | null }>} */
const chosen = reactive({})
// The price list stands on the same page: the owner may add what is missing meanwhile
watch(
  () => props.items,
  (items) => {
    for (const { id: key } of items) chosen[key] ??= { ticked: false, quantity: 1 }
  },
  { immediate: true },
)
const lines = computed(() => props.items.filter((item) => chosen[item.id]?.ticked))
const error = ref('')
watch(chosen, () => (error.value = ''))

function choose() {
  if (!lines.value.length) {
    error.value = 'Tick at least one line.'
    return
  }
  const empty = lines.value.find((item) => !chosen[item.id].quantity)
  if (empty) {
    error.value = `How many: ${empty.name}?`
    return
  }
  error.value = ''
  emit(
    'choose',
    lines.value.map((item) => ({ item_id: item.id, quantity: String(chosen[item.id].quantity) })),
  )
}
</script>

<template>
  <form
    class="choose"
    @submit.prevent="choose"
  >
    <fieldset>
      <legend>What goes into the quote?</legend>
      <div
        v-for="item in items"
        :key="item.id"
        class="line"
      >
        <Checkbox
          v-model="chosen[item.id].ticked"
          binary
          :input-id="`${id}-${item.id}`"
        />
        <label :for="`${id}-${item.id}`">
          {{ item.name }}
          <small class="muted">{{ priceFor(item, currency) }}</small>
        </label>
        <InputNumber
          v-if="chosen[item.id].ticked"
          v-model="chosen[item.id].quantity"
          :aria-label="`How many: ${item.name}`"
          :min="0"
          :max="10000"
          :max-fraction-digits="2"
          locale="en-IN"
          size="small"
          input-class="how-many"
        />
      </div>
    </fieldset>
    <p
      v-if="error"
      role="alert"
      class="error"
    >
      {{ error }}
    </p>
    <div class="buttons">
      <Button
        type="submit"
        label="Prepare the quote"
        size="small"
        :loading="sending"
      />
      <Button
        type="button"
        label="Back"
        severity="secondary"
        text
        size="small"
        :disabled="sending"
        @click="emit('back')"
      />
    </div>
  </form>
</template>

<style scoped>
.choose {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

fieldset {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  border: 0;
}

legend {
  margin-bottom: 0.5rem;
  padding: 0;
  font-weight: 500;
}

.line {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  min-height: 2.25rem;
}

.line label {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
  cursor: pointer;
}

.line small {
  display: block;
}

.line :deep(.how-many) {
  width: 5.5rem;
  text-align: right;
}

.error {
  color: var(--p-red-700);
}
</style>
