<script setup>
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable from 'primevue/datatable'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import MovementsDrawer from '@/components/stock/MovementsDrawer.vue'
import { useUrlSelection } from '@/composables/useUrlSelection.js'
import { formatDays, formatMoney, formatQuantity } from '@/lib/format.js'
import { useItemsStore } from '@/stores/inventory.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const items = useItemsStore()
const { selectedId, open, close } = useUrlSelection('item')

const ALL = 'all'
const kind = ref(ALL)
const kindOptions = [
  { value: ALL, label: 'Products and materials' },
  { value: 'product', label: 'Products' },
  { value: 'material', label: 'Materials' },
]

const companyId = computed(() =>
  session.hasPack('inventory') ? session.currentCompanyId : null,
)

function load() {
  return items.load(companyId.value, { kind: kind.value === ALL ? null : kind.value })
}

watch(
  [companyId, kind],
  ([id]) => {
    if (id) load()
  },
  { immediate: true },
)

const selectedItem = computed(
  () => items.items?.find((item) => item.id === selectedId.value) ?? null,
)

/** Nothing loaded yet, so "try again" starts over; otherwise it continues the list. */
function retry() {
  if (items.items) items.loadMore()
  else load()
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Stock</h1>
        <p class="muted">
          What you have and how long it lasts. Select a name to see what moved.
        </p>
      </div>
      <Select
        v-model="kind"
        :options="kindOptions"
        option-label="label"
        option-value="value"
        aria-label="Show"
        size="small"
      />
    </header>

    <p
      v-if="!items.items && !items.error"
      class="muted"
    >
      Loading your stock...
    </p>
    <DataTable
      v-else-if="items.items"
      :value="items.items"
      data-key="id"
      size="small"
      class="panel"
    >
      <template #empty>
        There are no products or materials yet.
      </template>
      <Column header="Name">
        <template #body="{ data }">
          <button
            type="button"
            class="link-button"
            @click="open(data.id)"
          >
            {{ data.name }}
          </button>
          <small class="muted item-kind">
            <template v-if="data.kind === 'material'">Material</template>
            <template v-else>
              Product{{ data.sale_price_minor ? ` · sells for ${formatMoney(data.sale_price_minor)}` : '' }}
            </template>
          </small>
        </template>
      </Column>
      <Column
        header="In stock"
        header-class="right"
        body-class="right"
      >
        <template #body="{ data }">
          <span class="amount">{{ formatQuantity(data.on_hand, data.unit) }}</span>
        </template>
      </Column>
      <Column header="Lasts about">
        <template #body="{ data }">
          <span class="lasts">
            <span
              v-if="data.days_left !== null"
              class="nowrap"
            >{{ formatDays(data.days_left) }}</span>
            <span
              v-else
              class="muted"
            >Not used lately</span>
            <Tag
              v-if="data.reorder"
              severity="warn"
              value="Reorder"
            />
          </span>
        </template>
      </Column>
    </DataTable>

    <LoadError
      v-if="items.error"
      :message="items.error.message"
      @retry="retry"
    />
    <div v-else-if="items.nextCursor">
      <Button
        label="Show more"
        severity="secondary"
        outlined
        size="small"
        :loading="items.loading"
        @click="items.loadMore"
      />
    </div>

    <MovementsDrawer
      v-if="companyId"
      :company-id="companyId"
      :item="selectedItem"
      @close="close"
    />
  </section>
</template>

<style scoped>
.item-kind {
  display: block;
}

.lasts {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.25rem 0.5rem;
}
</style>
