<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

import EnquiryCard from '@/components/clients/EnquiryCard.vue'
import NewEnquiry from '@/components/clients/NewEnquiry.vue'
import RepeatingBills from '@/components/clients/RepeatingBills.vue'
import SupportBox from '@/components/clients/SupportBox.vue'
import PriceList from '@/components/clients/PriceList.vue'
import LoadError from '@/components/common/LoadError.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { usePolling } from '@/composables/usePolling.js'
import { lookAgainIn } from '@/lib/clientWork.js'
import { useEnquiriesStore, usePriceListStore } from '@/stores/clientWork.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const enquiries = useEnquiriesStore()
const prices = usePriceListStore()
const { openTaskId, openTask } = useOpenTask()

const companyId = computed(() =>
  session.hasPack('client_work') && session.isOwner ? session.currentCompanyId : null,
)
const writing = ref(false)
const priceList = ref(null)

const items = computed(
  () => prices.data?.items.filter((item) => item.status === 'active') ?? [],
)
const noPrices = computed(() => prices.data !== null && !items.value.length)

const load = () => enquiries.load(companyId.value)
const loadPrices = () => prices.load(companyId.value)

watch(
  companyId,
  (id) => {
    writing.value = false
    if (!id) return
    enquiries.start(id)
    loadPrices()
  },
  { immediate: true },
)
// The owner may have approved something in the drawer
watch(openTaskId, (id) => {
  if (!id && companyId.value) load()
})
usePolling(load, () => (companyId.value ? lookAgainIn(enquiries.data?.enquiries) : null))

// An order opened from the office (S45-12): its card comes into view once it is loaded
const route = useRoute()
let shown = ''
watch(
  () => enquiries.data,
  async () => {
    if (!route.hash || route.hash === shown) return
    await nextTick()
    const card = document.getElementById(route.hash.slice(1))
    if (!card) return
    shown = route.hash
    card.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  },
)

function added() {
  writing.value = false
  load()
}

async function writePrices() {
  priceList.value?.startNew()
  await nextTick()
  priceList.value?.$el.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
}
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Clients</h1>
        <p class="muted">
          From the enquiry to the last payment. Every price in a quote comes from your price list.
        </p>
      </div>
      <Button
        v-if="!writing"
        label="New order"
        @click="writing = true"
      />
    </header>

    <NewEnquiry
      v-if="writing"
      :company-id="companyId"
      @added="added"
      @back="writing = false"
    />

    <SupportBox
      v-if="companyId"
      :company-id="companyId"
    />

    <Message
      v-if="noPrices"
      severity="info"
    >
      <p>First write down what you sell and for how much. Without it nobody can prepare a quote.</p>
      <button
        type="button"
        class="link-button"
        @click="writePrices"
      >
        Write my price list
      </button>
    </Message>
    <p
      v-else-if="enquiries.data && !enquiries.data.ai_reads"
      class="muted"
    >
      The AI may not read texts of this company, so you choose the lines of a quote yourself.
      <RouterLink :to="{ name: 'this-company', hash: '#ai' }">
        See if you want to allow it
      </RouterLink>
    </p>

    <LoadError
      v-if="enquiries.error"
      :message="enquiries.error.message"
      @retry="load"
    />
    <p
      v-else-if="!enquiries.data"
      class="muted"
    >
      Loading the enquiries...
    </p>
    <p
      v-else-if="!enquiries.data.enquiries.length && !writing"
      class="muted"
    >
      There is no enquiry yet. When somebody writes to you, press "New order" and paste the text.
    </p>
    <template v-if="enquiries.data">
      <EnquiryCard
        v-for="enquiry in enquiries.data.enquiries"
        :key="enquiry.id"
        :company-id="companyId"
        :enquiry="enquiry"
        :items="items"
        :currency="enquiries.data.currency"
        :ai-reads="enquiries.data.ai_reads"
        @changed="load"
        @open="openTask"
      />
      <div v-if="enquiries.hasMore">
        <Button
          label="Show more"
          severity="secondary"
          outlined
          size="small"
          :loading="enquiries.loading"
          @click="enquiries.loadMore(companyId)"
        />
      </div>
      <p
        v-if="enquiries.isCut"
        class="muted"
      >
        Only the newest 200 enquiries are shown.
      </p>
    </template>

    <section class="section">
      <h2>Your price list</h2>
      <LoadError
        v-if="prices.error"
        :message="prices.error.message"
        @retry="loadPrices"
      />
      <PriceList
        v-if="prices.data"
        ref="priceList"
        :company-id="companyId"
        :items="prices.data.items"
        :currency="prices.data.currency"
        @changed="loadPrices"
      />
      <RepeatingBills
        :company-id="companyId"
        :currency="prices.data?.currency ?? 'INR'"
      />
    </section>
  </section>
</template>
