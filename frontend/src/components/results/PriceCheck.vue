<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { onMounted, ref } from 'vue'

import { changePriceItem, getPriceList } from '@/api/clientWork.js'
import { formatMoney } from '@/lib/format.js'
import { useSessionStore } from '@/stores/session.js'

/** The monthly look at the prices: what each service earns an hour, and Tara's word on it. The
 * verdict is code's; only the owner's press changes a price. */
const props = defineProps({
  result: { type: Object, required: true },
})

const session = useSessionStore()
const now = ref({})
const failed = ref('')
const busy = ref('')

const money = (amount) => formatMoney(amount, props.result.currency || 'INR')

const VERDICTS = {
  raise: 'Worth raising',
  keep: 'Keep the price',
  not_enough: 'Not enough work to say',
}

async function load() {
  try {
    const { items } = await getPriceList(session.currentCompanyId)
    now.value = Object.fromEntries(items.map((each) => [each.id, each.price_minor]))
  } catch {
    // The card still reads without it
  }
}
onMounted(load)

/** The price in the list today, when it is no longer the one that was checked. */
const changedTo = (card) => {
  const current = now.value[card.price_item_id]
  return current !== undefined && current !== card.price_minor ? current : null
}

async function change(card) {
  busy.value = card.price_item_id
  failed.value = ''
  try {
    await changePriceItem(session.currentCompanyId, card.price_item_id, {
      price_minor: card.proposed_minor,
    })
    now.value = { ...now.value, [card.price_item_id]: card.proposed_minor }
  } catch (error) {
    failed.value = error.message
  } finally {
    busy.value = ''
  }
}

const tiles = (card) => [
  ['Jobs', String(card.jobs)],
  ['Price now', money(card.price_minor)],
  ['Average price', money(card.average_price_minor)],
  ['Rounds', String(card.rounds)],
  ['Days', String(card.days)],
  ['Hours', String(card.hours)],
  ['Earned an hour', card.an_hour_minor === null ? '—' : money(card.an_hour_minor)],
]
</script>

<template>
  <div class="price-check">
    <p
      v-if="result.average_an_hour_minor"
      class="headline"
    >
      Your work earns {{ money(result.average_an_hour_minor) }} an hour on average.
    </p>
    <p
      v-if="result.note"
      class="muted"
    >
      {{ result.note }}
    </p>
    <p
      v-if="!result.cards?.length"
      class="muted"
    >
      There are no services with jobs to look at yet.
    </p>
    <Message
      v-if="failed"
      severity="error"
      :closable="false"
    >
      {{ failed }}
    </Message>
    <article
      v-for="card in result.cards"
      :key="card.price_item_id"
      class="card"
    >
      <h3>
        {{ card.service }}
        <span
          class="verdict"
          :class="card.verdict"
        >{{ VERDICTS[card.verdict] }}</span>
      </h3>
      <dl class="tiles">
        <div
          v-for="[label, value] in tiles(card)"
          :key="label"
        >
          <dt>{{ label }}</dt>
          <dd>{{ value }}</dd>
        </div>
      </dl>
      <p
        v-for="(line, at) in card.sentences"
        :key="at"
      >
        {{ line }}
      </p>
      <template v-if="card.verdict === 'raise'">
        <p
          v-if="changedTo(card) !== null"
          class="done"
        >
          Changed to {{ money(changedTo(card)) }}.
        </p>
        <Button
          v-else
          :label="`Change the price to ${money(card.proposed_minor)}`"
          :loading="busy === card.price_item_id"
          @click="change(card)"
        />
      </template>
    </article>
  </div>
</template>

<style scoped>
.price-check {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.card {
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
  padding: 1rem;
  border: 1px solid var(--p-content-border-color, #e5e5e5);
  border-radius: 0.75rem;
}
h3 {
  margin: 0;
  display: flex;
  gap: 0.75rem;
  align-items: baseline;
  flex-wrap: wrap;
}
.verdict {
  font-size: 0.85rem;
  font-weight: 500;
  color: #666;
}
.verdict.raise {
  color: #008a17;
}
.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(7.5rem, 1fr));
  gap: 0.5rem;
  margin: 0;
}
.tiles dt {
  font-size: 0.8rem;
  color: #666;
}
.tiles dd {
  margin: 0;
  font-size: 1.25rem;
  font-weight: 600;
}
.done {
  margin: 0;
  font-weight: 600;
  color: #008a17;
}
</style>
