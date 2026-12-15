/**
 * The org chart of the company on screen, shared by the Company and Employees views.
 */

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { getOrgGraph } from '@/api/companies.js'
import { buildOrgTree } from '@/lib/orgTree.js'

export const useOrgStore = defineStore('org', () => {
  /** @type {import('vue').Ref<import('@/api/companies.js').OrgGraph | null>} */
  const graph = ref(null)
  const loading = ref(false)
  /** @type {import('vue').Ref<import('@/api/client.js').ApiError | null>} */
  const error = ref(null)

  const tree = computed(() => (graph.value ? buildOrgTree(graph.value) : []))
  const membersById = computed(() => new Map((graph.value?.members ?? []).map((m) => [m.id, m])))
  const departmentsById = computed(
    () => new Map((graph.value?.departments ?? []).map((d) => [d.id, d])),
  )

  /** @param {string | null | undefined} id */
  const nameOf = (id) =>
    (membersById.value.get(id) ?? graph.value?.former?.find((m) => m.id === id))?.display_name ??
    'An employee'

  // Only the latest request may change the state, so switching companies
  // quickly never shows the previous company's team.
  let latest = 0

  /**
   * @param {string} companyId
   * @param {{ force?: boolean }} [options] force: reload even if this company is shown
   */
  async function load(companyId, { force = false } = {}) {
    if (!force && graph.value?.company_id === companyId && !error.value) return
    const request = ++latest
    loading.value = true
    error.value = null
    if (graph.value?.company_id !== companyId) graph.value = null
    try {
      const result = await getOrgGraph(companyId)
      if (request === latest) graph.value = result
    } catch (e) {
      if (request === latest) error.value = /** @type {any} */ (e)
    } finally {
      if (request === latest) loading.value = false
    }
  }

  /** Who the owner talks to: the AI employee at the top who may be asked. */
  const head = computed(() => {
    const contacts = (graph.value?.members ?? []).filter((m) => m.kind === 'ai' && m.owner_contact)
    return contacts.find((m) => !m.reports_to_id) ?? contacts[0] ?? null
  })

  return { graph, loading, error, tree, head, membersById, departmentsById, nameOf, load }
})
