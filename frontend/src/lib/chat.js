/** Putting the messages of a room in order: lines, and the replies under the line they answer. */

/**
 * @param {import('@/api/chat.js').ChatMessage[]} messages in the order they were written
 * @returns {{ message: import('@/api/chat.js').ChatMessage, replies: import('@/api/chat.js').ChatMessage[] }[]}
 */
export function threadsOf(messages) {
  const roots = new Map(messages.map((each) => [each.id, { message: each, replies: [] }]))
  const lines = []
  for (const each of messages) {
    const root = each.thread_id ? roots.get(each.thread_id) : null
    if (root) root.replies.push(each)
    else lines.push(roots.get(each.id))
  }
  return lines
}

const STATUS = {
  given: 'Given',
  started: 'Doing',
  handed_in: 'To check',
  sent_back: 'Sent back',
  done: 'Done',
  succeeded: 'Done',
  cancelled: 'Stopped',
  pending: 'Waiting',
  running: 'Doing',
  waiting_approval: 'Waiting for you',
  needs_help: 'Needs help',
  failed: 'Stopped',
}

/** @param {string | null} status */
export const statusWords = (status) => (status ? (STATUS[status] ?? status) : '')

/**
 * Merge new messages into the ones on screen: the same line twice stays one line.
 * @param {import('@/api/chat.js').ChatMessage[]} old
 * @param {import('@/api/chat.js').ChatMessage[]} fresh
 */
export function merged(old, fresh) {
  const seen = new Map(old.map((each) => [each.id, each]))
  for (const each of fresh) seen.set(each.id, each)
  return [...seen.values()].sort((a, b) => a.seq - b.seq)
}
