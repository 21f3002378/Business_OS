/** The window of the talk: open or closed, what was typed, and the messages. */

import { defineStore } from 'pinia'
import { computed, ref, shallowRef, watch } from 'vue'

import { getTalk } from '@/api/talk.js'
import { remoteRecord } from '@/lib/remote.js'

const OPEN = 'businessos.talk.open'

/** Below 80rem the window lies over the page, so a page that opens afresh starts without it. */
const COVERS_THE_PAGE = '(max-width: 79.99rem)'
export const coversThePage = () => Boolean(window.matchMedia?.(COVERS_THE_PAGE).matches)

function wasOpen() {
  try {
    return sessionStorage.getItem(OPEN) === 'yes' && !coversThePage()
  } catch {
    return false // storage can be blocked by the browser
  }
}

export const useTalkStore = defineStore('talk', () => {
  /** Remembered for this tab: the talk is still open on the next page. */
  const open = ref(wasOpen())
  watch(open, (now) => {
    try {
      sessionStorage.setItem(OPEN, now ? 'yes' : 'no')
    } catch {
      // it then stays open until the page is loaded again
    }
  })
  /** What was typed and not sent yet. */
  const draft = ref('')
  /** Typed on another page (Home): the window sends it as soon as it is open. */
  const outbox = ref('')

  /** Who is talked to: null is the head (S18-04). */
  const contact = ref(null)
  const record = remoteRecord(getTalk)
  /** Older messages that were asked for. @type {import('vue').ShallowRef<any[]>} */
  const older = shallowRef([])
  const olderMore = ref(null)
  let shownFor = null

  /** @param {string} companyId */
  function load(companyId) {
    if (companyId !== shownFor) {
      shownFor = companyId
      older.value = []
      olderMore.value = null
      draft.value = ''
      contact.value = null
    }
    return record.load(companyId, contact.value ?? undefined)
  }

  const messages = computed(() => {
    const latest = record.data.value?.messages ?? []
    const first = latest[0]?.seq ?? Infinity
    return [...older.value.filter((each) => each.seq < first), ...latest]
  })
  const more = computed(() => olderMore.value ?? record.data.value?.more ?? false)

  /** @param {string} companyId */
  async function loadOlder(companyId) {
    const first = messages.value[0]?.seq
    if (!first) return
    const found = await getTalk(companyId, contact.value ?? undefined, first)
    if (companyId !== shownFor) return
    older.value = [...found.messages, ...older.value]
    olderMore.value = found.more
  }

  /** The talk was deleted: nothing of it stays on the screen. */
  function clear() {
    older.value = []
    olderMore.value = null
  }

  /** @param {string | null} memberId */
  function talkTo(memberId) {
    contact.value = memberId
    older.value = []
    olderMore.value = null
    draft.value = ''
  }

  return { open, draft, contact, talkTo, outbox, ...record, load, messages, more, loadOlder, clear }
})
