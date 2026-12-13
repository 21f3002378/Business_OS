/** Tasks in the owner's words. */

import { formatMoment } from '@/lib/format.js'

/** @typedef {import('@/api/tasks.js').Task} Task */

const STATES = {
  pending: { label: 'Starts soon', severity: 'info' },
  ready: { label: 'Starts soon', severity: 'info' },
  running: { label: 'Working', severity: 'info' },
  waiting_children: { label: 'With colleagues', severity: 'info' },
  retry_scheduled: { label: 'Waiting', severity: 'secondary' },
  waiting_approval: { label: 'Needs your approval', severity: 'warn' },
  needs_help: { label: 'Needs help', severity: 'warn' },
  done: { label: 'Done', severity: 'success' },
  failed: { label: 'Not done', severity: 'danger' },
  cancelled: { label: 'Cancelled', severity: 'secondary' },
}

/**
 * @param {Pick<Task, 'status'>} task
 * @returns {{ label: string, severity: string }} for a Tag
 */
export function taskState({ status }) {
  return STATES[status] ?? { label: status, severity: 'secondary' }
}

/**
 * Whether the employee is on it, so asking for the same thing again is pointless.
 * @param {Pick<Task, 'status'>} task
 */
export function isMoving({ status }) {
  return ['pending', 'ready', 'running', 'waiting_children', 'retry_scheduled'].includes(status)
}

/**
 * What happened, as one or two short sentences.
 * @param {Task} task
 * @param {string} who the employee's name
 * @param {string} [teller] who tells the owner about problems, when that is somebody else
 * @returns {string}
 */
export function taskSentence(task, who, teller = who) {
  const reason = task.status_reason ? ` ${task.status_reason}` : ''
  switch (task.status) {
    case 'pending':
    case 'ready':
      return `${who} is about to start.`
    case 'running':
      return `${who} is working on it now.`
    case 'retry_scheduled':
      return task.next_attempt_at
        ? `${who} continues ${formatMoment(task.next_attempt_at)}.${reason}`
        : `${who} continues soon.${reason}`
    case 'waiting_children':
      return `${who} gave this to colleagues and waits for their answers.${reason}`
    case 'waiting_approval':
      return `${who} is waiting for an answer.${reason}`
    case 'needs_help':
      return teller === who
        ? `${who} could not finish this.${reason}`
        : `${teller} says: ${who} could not finish this.${reason}`
    case 'done':
      return task.headline ?? `${who} finished this.`
    case 'cancelled':
      return `This was cancelled.${reason}`
    default:
      return `This was not done.${reason}`
  }
}

const SOON = 3_000
const LATER = 30_000

/**
 * How long to wait before asking the server again; null when nothing will change by itself.
 * @param {Pick<Task, 'status'>[]} tasks
 * @returns {number | null} milliseconds
 */
export function pollDelay(tasks) {
  const moving = tasks.filter(isMoving)
  if (!moving.length) return null
  // A task that waits for its next try may wait for minutes, or until tomorrow
  return moving.every((task) => task.status === 'retry_scheduled') ? LATER : SOON
}
