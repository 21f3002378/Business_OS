<script setup>
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, nextTick, ref, useId } from 'vue'

import { addPriceItem, changePriceItem } from '@/api/clientWork.js'
import { formatMoney } from '@/lib/format.js'

/** What the company sells and for how much. Quotes take their prices only from here. */

const props = defineProps({
  companyId: { type: String, required: true },
  items: {
    type: /** @type {import('vue').PropType<import('@/api/clientWork.js').PriceItem[]>} */ (Array),
    required: true,
  },
  currency: { type: String, required: true },
})

const emit = defineEmits(['changed'])

const nameId = useId()
const unitId = useId()
const priceId = useId()

const active = computed(() => props.items.filter((item) => item.status === 'active'))
const away = computed(() => props.items.filter((item) => item.status === 'archived'))
const showAway = ref(false)

/** The id of the line that is changed, 'new' for a new one, or null. */
const editing = ref(null)
const name = ref('')
const unit = ref('')
/** In whole rupees (or another currency's main unit). */
const price = ref(null)
const sending = ref(false)
const error = ref('')
const nameInput = ref(null)

/** @param {import('@/api/clientWork.js').PriceItem | null} item */
async function edit(item) {
  editing.value = item?.id ?? 'new'
  name.value = item?.name ?? ''
  unit.value = item?.unit ?? 'each'
  price.value = item ? item.price_minor / 100 : null
  error.value = ''
  await nextTick()
  nameInput.value?.$el.focus()
}

/** @param {() => Promise<unknown>} request */
async function send(request) {
  if (sending.value) return false
  sending.value = true
  error.value = ''
  try {
    await request()
    emit('changed')
    return true
  } catch (e) {
    error.value = e.message
    return false
  } finally {
    sending.value = false
  }
}

async function save() {
  if (!name.value.trim() || !unit.value.trim() || !price.value) {
    error.value = 'Write what it is, what you count, and the price.'
    return
  }
  const wanted = {
    name: name.value.trim(),
    unit: unit.value.trim(),
    price_minor: Math.round(price.value * 100),
  }
  const id = editing.value
  const saved = await send(() =>
    id === 'new'
      ? addPriceItem(props.companyId, wanted)
      : changePriceItem(props.companyId, id, wanted),
  )
  if (saved) editing.value = null
}

/** @param {string} id @param {'active' | 'archived'} status */
async function setStatus(id, status) {
  if (await send(() => changePriceItem(props.companyId, id, { status }))) editing.value = null
}

defineExpose({ startNew: () => edit(null) })
</script>

<template>
  <div class="price-list">
    <ul
      v-if="active.length"
      class="panel lines"
    >
      <li
        v-for="item in active"
        :key="item.id"
      >
        <span class="what">
          {{ item.name }}
          <small class="muted">{{ item.unit }}</small>
        </span>
        <span class="amount">{{ formatMoney(item.price_minor, currency) }}</span>
        <Button
          label="Change"
          :aria-label="`Change ${item.name}`"
          severity="secondary"
          text
          size="small"
          @click="edit(item)"
        />
      </li>
    </ul>

    <form
      v-if="editing"
      class="panel edit"
      @submit.prevent="save"
    >
      <div class="field wide">
        <label :for="nameId">What do you sell?</label>
        <InputText
          :id="nameId"
          ref="nameInput"
          v-model="name"
          maxlength="80"
          placeholder="Website page"
        />
      </div>
      <div class="field">
        <label :for="unitId">Counted in</label>
        <InputText
          :id="unitId"
          v-model="unit"
          maxlength="20"
          placeholder="each, page, hour, month"
        />
      </div>
      <div class="field">
        <label :for="priceId">Price for one</label>
        <InputNumber
          v-model="price"
          :input-id="priceId"
          mode="currency"
          :currency="currency"
          locale="en-IN"
          :min="0"
          :max-fraction-digits="2"
          :min-fraction-digits="0"
        />
      </div>
      <div class="buttons">
        <Button
          type="submit"
          label="Save"
          :loading="sending"
        />
        <Button
          type="button"
          label="Back"
          severity="secondary"
          text
          :disabled="sending"
          @click="editing = null"
        />
        <Button
          v-if="editing !== 'new'"
          type="button"
          label="Take it out"
          severity="danger"
          text
          :disabled="sending"
          @click="setStatus(editing, 'archived')"
        />
      </div>
      <small class="muted">Quotes that you have approved keep their prices.</small>
    </form>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <div
      v-if="!editing"
      class="buttons"
    >
      <Button
        label="Add a line"
        severity="secondary"
        outlined
        size="small"
        @click="edit(null)"
      />
      <button
        v-if="away.length"
        type="button"
        class="link-button"
        :aria-expanded="showAway"
        @click="showAway = !showAway"
      >
        {{ showAway ? 'Hide what you took out' : `Taken out (${away.length})` }}
      </button>
    </div>
    <ul
      v-if="showAway && away.length && !editing"
      class="panel lines"
    >
      <li
        v-for="item in away"
        :key="item.id"
        class="muted"
      >
        <span class="what">{{ item.name }} <small>{{ item.unit }}</small></span>
        <span class="amount">{{ formatMoney(item.price_minor, currency) }}</span>
        <Button
          label="Bring back"
          :aria-label="`Bring back ${item.name}`"
          severity="secondary"
          text
          size="small"
          :disabled="sending"
          @click="setStatus(item.id, 'active')"
        />
      </li>
    </ul>
  </div>
</template>

<style scoped>
.price-list {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.lines {
  margin: 0;
  padding: 0.25rem 1.25rem;
  list-style: none;
}

.lines li {
  display: flex;
  align-items: center;
  gap: 0.5rem 1rem;
  padding: 0.375rem 0;
}

.lines li + li {
  border-top: 1px solid var(--p-content-border-color);
}

.what {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}

.what small {
  display: block;
}

.edit {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem;
  padding: 1.25rem;
}

.edit .field {
  min-width: min(100%, 11rem);
}

.edit .wide {
  flex: 1;
}

.edit > small {
  flex-basis: 100%;
}
</style>
