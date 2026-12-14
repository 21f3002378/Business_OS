/** Enquiries with their quotes and jobs, and the price list. */

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { getPriceList, listEnquiries } from '@/api/clientWork.js'
import { remoteRecord } from '@/lib/remote.js'

const PAGE = 20
/** The server gives at most this many at once. */
const MOST = 200

export const usePriceListStore = defineStore('priceList', () => remoteRecord(getPriceList))

export const useEnquiriesStore = defineStore('enquiries', () => {
  const wanted = ref(PAGE)
  // Always from the newest on, so that looking again never loses what "Show more" added
  const { data, loading, error, load } = remoteRecord((companyId) =>
    listEnquiries(companyId, { limit: wanted.value }),
  )

  const hasMore = computed(() => Boolean(data.value?.next_cursor) && wanted.value < MOST)
  /** There are older ones that this page cannot show. */
  const isCut = computed(() => Boolean(data.value?.next_cursor) && wanted.value >= MOST)

  /** @param {string} companyId */
  function start(companyId) {
    wanted.value = PAGE
    return load(companyId)
  }

  /** @param {string} companyId */
  function loadMore(companyId) {
    wanted.value = Math.min(MOST, wanted.value + PAGE)
    return load(companyId)
  }

  return { data, loading, error, hasMore, isCut, load, start, loadMore }
})
