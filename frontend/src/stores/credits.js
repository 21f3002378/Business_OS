/** The credits of the owner on screen: what a button costs, and what is left. */

import { defineStore } from 'pinia'
import { ref } from 'vue'

import { askForCredits, getCredits } from '@/api/wallet.js'

export const useCreditsStore = defineStore('credits', () => {
  /** @type {import('vue').Ref<import('@/api/wallet.js').CreditsState | null>} */
  const state = ref(null)

  /** @param {string} companyId */
  async function load(companyId) {
    try {
      state.value = await getCredits(companyId)
    } catch {
      state.value = null // not the owner, or not reachable: nothing is shown
    }
  }

  /** What to write after a button: " · 10 credits", or nothing when credits are off or free. */
  function priceWords(/** @type {string} */ kind) {
    const price = state.value?.on ? state.value.prices[kind] : 0
    return price ? ` · ${price} credit${price === 1 ? '' : 's'}` : ''
  }

  async function ask(/** @type {string} */ note) {
    state.value = await askForCredits(note)
  }

  return { state, load, priceWords, ask }
})
