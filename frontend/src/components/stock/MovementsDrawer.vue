<script setup>
import Button from 'primevue/button'
import Drawer from 'primevue/drawer'
import { computed, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import { formatChange, formatDay, formatQuantity } from '@/lib/format.js'
import { movementLabel } from '@/lib/labels.js'
import { useMovementsStore } from '@/stores/inventory.js'

const props = defineProps({
  companyId: { type: String, required: true },
  /** The item to show; null keeps the drawer closed. */
  item: {
    type: /** @type {import('vue').PropType<import('@/api/inventory.js').Item | null>} */ (Object),
    default: null,
  },
})

const emit = defineEmits(['close'])

const movements = useMovementsStore()

function load() {
  if (props.item) movements.load(props.companyId, { itemId: props.item.id })
}

watch(() => props.item?.id, load, { immediate: true })

/** Nothing loaded yet, so "try again" starts over; otherwise it continues the list. */
function retry() {
  if (movements.items) movements.loadMore()
  else load()
}

const visible = computed({
  get: () => props.item !== null,
  set: (open) => {
    if (!open) emit('close')
  },
})
</script>

<template>
  <Drawer
    v-model:visible="visible"
    position="right"
    :header="item?.name ?? 'Stock'"
    :style="{ width: 'min(28rem, 100vw)' }"
  >
    <div
      v-if="item"
      class="movements"
    >
      <p>
        In stock now: <strong>{{ formatQuantity(item.on_hand, item.unit) }}</strong>
      </p>

      <p
        v-if="!movements.items && !movements.error"
        class="muted"
      >
        Loading the history...
      </p>
      <p
        v-else-if="movements.items && !movements.items.length"
        class="muted"
      >
        This item has not moved yet.
      </p>
      <ul v-else-if="movements.items">
        <li
          v-for="movement in movements.items"
          :key="movement.id"
        >
          <span>
            {{ movementLabel(movement) }}
            <small class="muted">
              {{ formatDay(movement.moved_on) }}{{ movement.note ? ` · ${movement.note}` : '' }}
            </small>
          </span>
          <span class="change">{{ formatChange(movement.quantity, item.unit) }}</span>
        </li>
      </ul>

      <LoadError
        v-if="movements.error"
        :message="movements.error.message"
        @retry="retry"
      />
      <Button
        v-else-if="movements.nextCursor"
        label="Show more"
        severity="secondary"
        outlined
        size="small"
        :loading="movements.loading"
        @click="movements.loadMore"
      />
    </div>
  </Drawer>
</template>

<style scoped>
.movements {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.5rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

small {
  display: block;
}

.change {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
</style>
