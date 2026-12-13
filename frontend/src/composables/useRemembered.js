import { ref, watch } from 'vue'

const PREFIX = 'businessos.remembered.'

/** @param {string} key */
function read(key) {
  try {
    return JSON.parse(sessionStorage.getItem(PREFIX + key))
  } catch {
    return null // storage can be blocked by the browser
  }
}

/** @param {string} key @param {unknown} value */
function write(key, value) {
  try {
    if (value === null) sessionStorage.removeItem(PREFIX + key)
    else sessionStorage.setItem(PREFIX + key, JSON.stringify(value))
  } catch {
    // what was typed then lasts until the page is loaded again
  }
}

/**
 * What the owner typed and did not send yet. It is there again after a reload of this tab.
 * @template T
 * @param {string} key
 * @param {() => T} start the value when nothing is remembered
 * @param {(remembered: any) => boolean} [stillFits]
 * @returns {{ value: import('vue').Ref<T>, forget: () => void }}
 */
export function useRemembered(key, start, stillFits = () => true) {
  const remembered = read(key)
  const value = ref(remembered !== null && stillFits(remembered) ? remembered : start())
  const stop = watch(value, (now) => write(key, now), { deep: true })
  function forget() {
    stop()
    write(key, null)
  }
  return { value, forget }
}
