import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

/**
 * What is open in a drawer, kept in the URL (?<key>=<id>) so the back button closes
 * the drawer and a link can open it directly.
 * @param {string} key name in the query string
 */
export function useUrlSelection(key) {
  const route = useRoute()
  const router = useRouter()

  const selectedId = computed(() => {
    const value = route.query[key]
    return typeof value === 'string' ? value : null
  })

  /** @param {string} id */
  function open(id) {
    router.push({ query: { ...route.query, [key]: id } })
  }

  function close() {
    const query = { ...route.query }
    delete query[key]
    router.push({ query })
  }

  return { selectedId, open, close }
}
