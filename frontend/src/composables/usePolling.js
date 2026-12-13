import { onScopeDispose, watch } from 'vue'

/**
 * Ask the server again while something is going on, and stop when it is over.
 * A hidden browser tab does not ask.
 * @param {() => Promise<unknown>} load must not throw
 * @param {() => number | null} delay milliseconds until the next time; null stops it
 */
export function usePolling(load, delay) {
  /** @type {ReturnType<typeof setTimeout> | undefined} */
  let timer
  let over = false

  function schedule() {
    clearTimeout(timer)
    const wait = delay()
    if (wait !== null && !over) timer = setTimeout(ask, wait)
  }

  async function ask() {
    if (!document.hidden) await load()
    schedule()
  }

  watch(delay, schedule, { immediate: true })
  onScopeDispose(() => {
    over = true
    clearTimeout(timer)
  })
}
