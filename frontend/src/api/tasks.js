/** Work of the employees: read it, ask for it, try it again. */

import { api, withQuery } from './client.js'

/**
 * @typedef {'pending' | 'ready' | 'running' | 'done' | 'waiting_children' | 'waiting_approval'
 *   | 'retry_scheduled' | 'needs_help' | 'failed' | 'cancelled' | 'waiting_credits'
 *   | 'given' | 'started' | 'handed_in' | 'sent_back'} TaskStatus
 */

/**
 * @typedef {object} Task
 * @property {string} id
 * @property {string} type for example "inv.stock_report"
 * @property {string} title
 * @property {TaskStatus} status
 * @property {string | null} status_reason why it waits or needs help, in plain words
 * @property {string | null} headline the most important sentence of the result
 * @property {string | null} because what started it; null when the owner asked
 * @property {string | null} member_id who does it
 * @property {string | null} contact_id who tells the owner about it
 * @property {string} created_at
 * @property {string} updated_at
 * @property {string | null} next_attempt_at when a waiting task goes on
 * @property {HeldUp | null} [held_up] the colleague this task waits for, if that one is stuck
 */

/**
 * @typedef {Pick<Task, 'member_id' | 'status' | 'status_reason' | 'next_attempt_at'>} HeldUp
 */

/**
 * @typedef {object} Step
 * @property {number} seq
 * @property {'model' | 'tool' | 'code'} kind
 * @property {string} label what it did, in plain words
 * @property {string | null} error
 * @property {string[]} problems mistakes found in the AI's answer
 * @property {string | null} model
 * @property {number | null} latency_ms
 */

/**
 * @typedef {object} Run one attempt
 * @property {number} attempt
 * @property {'running' | 'done' | 'failed' | 'waiting' | 'abandoned'} status
 * @property {string} started_at
 * @property {string | null} finished_at
 * @property {string | null} error
 * @property {number} tokens_in
 * @property {number} tokens_out
 * @property {number | null} cost_micros millionths of a US dollar; null for staff
 * @property {Step[]} steps
 */

/**
 * @typedef {Task & {
 *   result: Record<string, any> | null,
 *   runs: Run[],
 *   approval: import('./approvals.js').Approval | null,
 *   parts: Task[],
 *   owner_mark: 'right' | 'wrong' | null,
 *   owner_note: string | null,
 * }} TaskDetail approval: the latest request to the owner; parts: what colleagues do for it
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/tasks`

/**
 * Newest first.
 * @param {string} companyId
 * @param {{ view?: 'today' | 'needs_you', memberId?: string, q?: string | null, cursor?: string | null }} [query]
 * @returns {Promise<{ items: Task[], nextCursor: string | null }>}
 */
export async function listTasks(companyId, { view, memberId, q, cursor } = {}) {
  const data = await api.get(withQuery(base(companyId), { view, member_id: memberId, q, cursor }))
  return { items: data.tasks, nextCursor: data.next_cursor }
}

/**
 * @param {string} companyId
 * @param {string} taskId
 * @returns {Promise<TaskDetail>}
 */
export function getTask(companyId, taskId) {
  return api.get(`${base(companyId)}/${encodeURIComponent(taskId)}`)
}

/**
 * Ask the CEO, or another contact, for something now. The task may go to somebody below. While
 * they are at it, this is that task. A `text` (1 to 4,000 characters) is a message for the work
 * of an own post (S47-06); with a text a new task is made every time.
 * @param {string} companyId
 * @param {{ memberId: string, type: string, text?: string }} work
 * @returns {Promise<Task>}
 */
export function askForWork(companyId, { memberId, type, text }) {
  return api.post(base(companyId), { member_id: memberId, type, ...(text ? { text } : {}) })
}

/**
 * @param {string} companyId
 * @param {string} taskId
 * @returns {Promise<Task>}
 */
export function retryTask(companyId, taskId) {
  return api.post(`${base(companyId)}/${encodeURIComponent(taskId)}/retry`)
}

/**
 * Close work that needs help and that nobody wants any more, with everything it belongs to.
 * @param {string} companyId
 * @param {string} taskId
 * @returns {Promise<Task>}
 */
export function dismissTask(companyId, taskId) {
  return api.post(`${base(companyId)}/${encodeURIComponent(taskId)}/dismiss`)
}

/**
 * Say whether finished work was good. The last word counts.
 * @param {string} companyId
 * @param {string} taskId
 * @param {'right' | 'wrong'} mark
 * @param {string} [note] needed for "wrong"
 * @returns {Promise<Task>}
 */
export function markTask(companyId, taskId, mark, note) {
  return api.post(`${base(companyId)}/${encodeURIComponent(taskId)}/mark`, {
    mark,
    note: note || null,
  })
}

/**
 * "This was wrong": the CEO proposes a better job card, or, when no AI may read this company,
 * the owner changes it by hand.
 * @param {string} companyId
 * @param {string} taskId the finished work
 * @param {string} words what was wrong
 * @returns {Promise<{ mode: 'ai' | 'by_hand', task_id: string | null, member_id: string, words: string }>}
 */
export function thisWasWrong(companyId, taskId, words) {
  return api.post(`${base(companyId)}/${encodeURIComponent(taskId)}/wrong`, { words })
}

/**
 * @typedef {object} JobProposal
 * @property {string} member_id
 * @property {string} member_name
 * @property {string} words
 * @property {{ op: string, number: number | null, text: string, before: string | null, reason: string }[]} changes
 * @property {'yes' | 'no' | null} answer
 */

/**
 * @param {string} companyId
 * @param {string} taskId the proposal task
 * @returns {Promise<JobProposal>}
 */
export function getProposal(companyId, taskId) {
  return api.get(`${base(companyId)}/${encodeURIComponent(taskId)}/proposal`)
}

/**
 * @param {string} companyId
 * @param {string} taskId the proposal task
 * @param {'yes' | 'no'} answer
 */
export function answerProposal(companyId, taskId, answer) {
  return api.post(`${base(companyId)}/${encodeURIComponent(taskId)}/proposal/${answer}`)
}
