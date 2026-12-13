/**
 * Data of one company that lives on the server, with loading and error states.
 *
 * Each `load` asks again, because numbers change while the owner works. What is on
 * screen stays until the answer arrives, unless the company changed: one company's
 * data is never shown under another's name, also when answers arrive out of order.
 */

import { ref, shallowRef } from 'vue'

/**
 * @template T
 * @param {(companyId: string, id?: string) => Promise<T>} fetchOne `id` when the company
 *   has more than one of these
 */
export function remoteRecord(fetchOne) {
  /** @type {import('vue').ShallowRef<T | null>} */
  const data = shallowRef(null)
  const loading = ref(false)
  /** @type {import('vue').ShallowRef<import('@/api/client.js').ApiError | null>} */
  const error = shallowRef(null)
  let shownFor = null
  let latest = 0

  /**
   * @param {string} companyId
   * @param {string} [id]
   */
  async function load(companyId, id) {
    const request = ++latest
    const wanted = id ? `${companyId}/${id}` : companyId
    if (wanted !== shownFor) data.value = null
    shownFor = wanted
    loading.value = true
    error.value = null
    try {
      const result = await (id ? fetchOne(companyId, id) : fetchOne(companyId))
      if (request === latest) data.value = result
    } catch (e) {
      if (request === latest) error.value = /** @type {any} */ (e)
    } finally {
      if (request === latest) loading.value = false
    }
  }

  return { data, loading, error, load }
}

/**
 * A list that arrives in pages.
 * @template T
 * @param {(companyId: string, query: Record<string, any>) =>
 *   Promise<{ items: T[], nextCursor: string | null }>} fetchPage
 */
export function remoteList(fetchPage) {
  /** @type {import('vue').ShallowRef<T[] | null>} null until the first answer */
  const items = shallowRef(null)
  const loading = ref(false)
  /** @type {import('vue').ShallowRef<import('@/api/client.js').ApiError | null>} */
  const error = shallowRef(null)
  /** @type {import('vue').Ref<string | null>} */
  const nextCursor = ref(null)
  let shown = { companyId: null, query: {} }
  let latest = 0

  /** @param {string | null} cursor */
  async function fetchFrom(cursor) {
    const request = ++latest
    const { companyId, query } = shown
    loading.value = true
    error.value = null
    try {
      const page = await fetchPage(companyId, { ...query, cursor })
      if (request !== latest) return
      items.value = cursor ? [...(items.value ?? []), ...page.items] : page.items
      nextCursor.value = page.nextCursor
    } catch (e) {
      if (request === latest) error.value = /** @type {any} */ (e)
    } finally {
      if (request === latest) loading.value = false
    }
  }

  /**
   * Show the first page.
   * @param {string} companyId
   * @param {Record<string, any>} [query] for example a filter
   */
  function load(companyId, query = {}) {
    const same =
      companyId === shown.companyId && JSON.stringify(query) === JSON.stringify(shown.query)
    if (!same) {
      items.value = null
      nextCursor.value = null
    }
    shown = { companyId, query }
    return fetchFrom(null)
  }

  /** Add the next page below what is shown. */
  function loadMore() {
    return fetchFrom(nextCursor.value)
  }

  return { items, loading, error, nextCursor, load, loadMore }
}
