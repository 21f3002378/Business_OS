import { watch } from 'vue'

import { usePolling } from '@/composables/usePolling.js'
import { useStreamStore } from '@/stores/live.js'

/**
 * Keep what is on the page up to date: look again after each change that the stream tells,
 * and every few seconds while there is no stream.
 * @param {() => Promise<unknown>} load must not throw
 * @param {() => number | null} delay without a stream: milliseconds until the next time; null
 *   when nothing will change by itself
 * @param {() => boolean} [shown] whether there is something to keep up to date
 */
export function useFollowing(load, delay, shown = () => true) {
  const stream = useStreamStore()
  watch(
    () => stream.change,
    () => {
      if (shown()) load()
    },
  )
  usePolling(load, () => (stream.connected || !shown() ? null : delay()))
}
