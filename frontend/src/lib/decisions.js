/** Requests that are closed, in the owner's words. */

import { requestWords } from '@/lib/requests.js'

/** @typedef {import('@/api/approvals.js').Approval} Approval */

const ENDINGS = {
  approved: { label: 'Approved', text: 'You approved this.', severity: 'success', done: true },
  by_rule: {
    label: 'By your rule',
    text: 'This was done because your rule allows it.',
    severity: 'success',
    done: true,
  },
  rejected: { label: 'Rejected', text: 'You said no.', severity: 'secondary' },
  changed: { label: 'Changed', text: 'You asked for a change.', severity: 'secondary' },
  outdated: { label: 'Outdated', text: 'Something changed in the meantime.', severity: 'warn' },
  expired: { label: 'No answer', text: 'Nobody answered in time.', severity: 'secondary' },
  withdrawn: { label: 'Closed', text: 'This was closed.', severity: 'secondary' },
}

/**
 * @param {Approval} approval
 * @returns {{ label: string, text: string, severity: string, done: boolean }} `text` says what was
 *   decided and what did not happen; `done` is true when the request was carried out
 */
export function endingOf(approval) {
  const { label, text, severity, done = false } = ENDINGS[approval.status] ?? ENDINGS.withdrawn
  return {
    label,
    text: done ? text : `${text} ${requestWords(approval.card).nothing}`,
    severity,
    done,
  }
}
