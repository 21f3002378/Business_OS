<script setup>
import Tag from 'primevue/tag'
import { computed, ref, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import MoneyCameIn from '@/components/money/MoneyCameIn.vue'
import { daysLateNow, formatDay, formatMoney, plural } from '@/lib/format.js'
import { useOpenBillsStore } from '@/stores/ledger.js'

/** What customers still have to pay, bill by bill. Without "Money came in" the app would keep
 * reminding people who have paid. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['paid'])

const FIRST = 8
const open = useOpenBillsStore()
const showAll = ref(false)
const bills = computed(() => {
  const all = open.data?.bills ?? []
  return showAll.value ? all : all.slice(0, FIRST)
})
/** "Late by 14 days", counted from today as on Home (review 3) */
function lateWords(bill) {
  const days = daysLateNow(bill.pay_by, 0)
  return days ? `Late by ${plural(days, 'day')}` : 'Late'
}
/** The last payment that was saved, said aloud. */
const saved = ref('')

const load = () => open.load(props.companyId)
watch(
  () => props.companyId,
  () => {
    showAll.value = false
    saved.value = ''
    load()
  },
  { immediate: true },
)

/**
 * @param {import('@/api/ledger.js').OpenBill} bill
 * @param {import('@/api/ledger.js').LedgerEntry} entry
 */
function paid(bill, entry) {
  saved.value = `${formatMoney(entry.amount_minor, open.data.currency)} from ${bill.contact_name} is written down.`
  load()
  emit('paid')
}
</script>

<template>
  <section class="section">
    <h2>Bills that are not paid</h2>
    <LoadError
      v-if="open.error"
      :message="open.error.message"
      @retry="load"
    />
    <p
      role="status"
      class="saved"
    >
      {{ saved }}
    </p>
    <ul
      v-if="bills.length"
      class="panel"
    >
      <li
        v-for="bill in bills"
        :key="bill.id"
      >
        <span class="who">
          {{ bill.contact_name }}
          <small class="muted">
            <!-- Our own invoices have their number in the description -->
            <template v-if="bill.reference && !bill.description.startsWith(bill.reference)">
              {{ bill.reference }} ·
            </template>
            {{ bill.description }} · to pay by {{ formatDay(bill.pay_by) }}
          </small>
        </span>
        <Tag
          v-if="bill.is_late"
          :value="lateWords(bill)"
          severity="warn"
        />
        <span class="amount">
          {{ formatMoney(bill.open_minor, open.data.currency) }}
          <small
            v-if="bill.open_minor < bill.amount_minor"
            class="muted"
          >of {{ formatMoney(bill.amount_minor, open.data.currency) }}</small>
        </span>
        <MoneyCameIn
          :company-id="companyId"
          :bill-id="bill.id"
          :open-minor="bill.open_minor"
          :currency="open.data.currency"
          :what="`${bill.reference ?? bill.description} of ${bill.contact_name}`"
          @paid="paid(bill, $event)"
        />
      </li>
    </ul>
    <p
      v-else-if="open.data"
      class="muted"
    >
      No bill is open.
    </p>
    <button
      v-if="open.data && open.data.bills.length > FIRST"
      type="button"
      class="link-button"
      :aria-expanded="showAll"
      @click="showAll = !showAll"
    >
      {{ showAll ? 'Show fewer' : `Show all ${open.data.bills.length}` }}
    </button>
  </section>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0.25rem 1.25rem;
  list-style: none;
}

li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 0.5rem 1rem;
  padding: 0.625rem 0;
}

li + li {
  border-top: 1px solid var(--p-content-border-color);
}

.who {
  flex: 1 1 14rem;
  min-width: 0;
  overflow-wrap: anywhere;
}

.who small {
  display: block;
}

.saved:empty {
  display: none;
}
</style>
