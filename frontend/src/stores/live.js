/** Live updates: one stream per browser tab, and what everybody does now. */

import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'

import { getLive, openStream } from '@/api/live.js'
import { remoteRecord } from '@/lib/remote.js'

export const useLiveStatusStore = defineStore('liveStatus', () => remoteRecord(getLive))

/** Several changes at the same moment lead to one new look. */
const TOGETHER = 300
/** The server says something every 15 seconds; after this the line is dead. */
const SILENCE = 40_000
/** After a refusal, for example while Redis is down. */
const AGAIN = 30_000

export const useStreamStore = defineStore('stream', () => {
  /** While this is false, pages ask every few seconds instead. */
  const connected = ref(false)
  /**
   * The latest change: which kinds of things ("task", "employee"); empty means anything.
   * A new object each time, so that pages can watch it.
   * @type {import('vue').ShallowRef<{ what: string[] } | null>}
   */
  const change = shallowRef(null)

  /** @type {string | null} */
  let companyId = null
  let close = () => {}
  /** @type {ReturnType<typeof setTimeout> | undefined} */
  let telling
  /** @type {ReturnType<typeof setTimeout> | undefined} */
  let watching
  /** @type {Set<string> | null} null: anything may have changed */
  let collected = new Set()

  /** @param {string[]} what */
  function changed(what) {
    alive()
    if (!what.length) collected = null
    what.forEach((each) => collected?.add(each))
    telling ??= setTimeout(() => {
      telling = undefined
      change.value = { what: [...(collected ?? [])] }
      collected = new Set()
    }, TOGETHER)
  }

  function alive() {
    connected.value = true
    connectIn(SILENCE)
  }

  /** @param {number} wait */
  function connectIn(wait) {
    clearTimeout(watching)
    watching = setTimeout(connect, wait)
  }

  /** @param {boolean} refused */
  function broken(refused) {
    connected.value = false
    connectIn(refused ? AGAIN : SILENCE)
  }

  function connect() {
    close()
    connected.value = false
    if (!companyId || typeof EventSource === 'undefined') return
    close = openStream(companyId, { changed, alive, broken })
    connectIn(SILENCE)
  }

  /**
   * Listen to this company instead of the one before; null stops.
   * @param {string | null} id
   */
  function listenTo(id) {
    clearTimeout(telling)
    clearTimeout(watching)
    telling = undefined
    collected = new Set()
    companyId = id
    connect()
  }

  return { connected, change, listenTo }
})
