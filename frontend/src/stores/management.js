/** The CEO's open cards of the weekly look (S45-06), shared by Decisions and the look's result. */

import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'

import * as management from '@/api/management.js'
import { useSessionStore } from '@/stores/session.js'

/** Those put aside with "Later" come last, as the server sorts them. */
const sorted = (cards) => [...cards].sort((a, b) => Number(a.later) - Number(b.later))

export const useManagementStore = defineStore('management', () => {
  const session = useSessionStore()

  /** @type {import('vue').ShallowRef<import('@/api/management.js').Proposal[] | null>} */
  const proposals = shallowRef(null)
  const hasWeeklyLook = ref(true)
  const loading = ref(false)
  /** @type {import('vue').ShallowRef<import('@/api/client.js').ApiError | null>} */
  const error = shallowRef(null)
  let shownFor = null
  let latest = 0

  const ownerOf = (companyId) =>
    session.memberships.find((each) => each.company_id === companyId)?.role === 'owner'

  /**
   * The open cards. Staff are not asked for them: the cards are the owner's (D43).
   * @param {string} companyId
   */
  async function load(companyId) {
    const request = ++latest
    if (companyId !== shownFor) proposals.value = null
    shownFor = companyId
    error.value = null
    if (!companyId || !ownerOf(companyId)) {
      proposals.value = null
      loading.value = false
      return
    }
    loading.value = true
    try {
      const found = await management.listProposals(companyId)
      if (request !== latest) return
      proposals.value = found.proposals
      hasWeeklyLook.value = found.has_weekly_look
    } catch (e) {
      if (request === latest) error.value = /** @type {any} */ (e)
    } finally {
      if (request === latest) loading.value = false
    }
  }

  /** @param {string} id */
  function drop(id) {
    if (proposals.value) proposals.value = proposals.value.filter((each) => each.id !== id)
  }

  /** @param {import('@/api/management.js').Proposal} card */
  function put(card) {
    if (!proposals.value) return
    const others = proposals.value.filter((each) => each.id !== card.id)
    proposals.value = sorted(card.state === 'open' ? [...others, card] : others)
  }

  /**
   * The main button. A switch or a setting is done now and its card goes; a team or a post
   * answers which card to open, and the card stays until that card's "Add" succeeds.
   * @param {string} companyId
   * @param {string} id
   */
  async function press(companyId, id) {
    const answer = await management.doProposal(companyId, id)
    if (answer.done) drop(id)
    return answer
  }

  /** @param {string} companyId @param {string} id */
  async function putAway(companyId, id) {
    put(await management.notNow(companyId, id))
  }

  /** @param {string} companyId @param {string} id */
  async function putLater(companyId, id) {
    put(await management.later(companyId, id))
  }

  /** @param {string} companyId */
  async function setUp(companyId) {
    const answer = await management.startWeeklyLook(companyId)
    hasWeeklyLook.value = true
    return answer
  }

  return {
    proposals,
    hasWeeklyLook,
    loading,
    error,
    load,
    drop,
    press,
    putAway,
    putLater,
    setUp,
    lookNow: management.lookNow,
  }
})
