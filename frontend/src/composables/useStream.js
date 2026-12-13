import { onScopeDispose, ref, watch } from 'vue'

import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'
import { useStreamStore } from '@/stores/live.js'

/**
 * Listen to the company on screen, for the whole app: once, in the layout. A hidden tab does
 * not listen, because a browser allows only a few connections to one address. When it is
 * looked at again, the new connection starts with "something changed".
 */
export function useStream() {
  const session = useSessionStore()
  const stream = useStreamStore()
  const org = useOrgStore()

  const hidden = ref(document.hidden)
  const look = () => (hidden.value = document.hidden)
  document.addEventListener('visibilitychange', look)

  watch(
    () => (hidden.value ? null : session.currentCompanyId),
    (companyId) => stream.listenTo(companyId),
    { immediate: true },
  )
  // Names and posts stand on every page
  watch(
    () => stream.change,
    ({ what }) => {
      const companyId = session.currentCompanyId
      const mayDiffer = !what.length || what.includes('employee')
      if (mayDiffer && org.graph?.company_id === companyId) org.load(companyId, { force: true })
    },
  )
  onScopeDispose(() => {
    document.removeEventListener('visibilitychange', look)
    stream.listenTo(null)
  })
}
