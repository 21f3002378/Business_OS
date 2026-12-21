/** What is going on now, and the stream that says when to look again. */

import { api, API_BASE } from './client.js'

/**
 * @typedef {object} PersonNow how much work a person has
 * @property {string} member_id
 * @property {number} to_do given, started or sent back
 * @property {number} handed_in waiting to be checked
 */

/**
 * @typedef {object} MemberNow an AI employee; people have no live status
 * @property {string} member_id
 * @property {'working' | 'needs_help' | 'waits_for_you' | 'waits_for_owner' | 'with_colleagues' | 'waiting'
 *   | 'comes_next' | 'free' | 'paused' | 'no_job'} state
 * @property {string | null} task_id
 * @property {string | null} title
 * @property {string | null} given_by_id the colleague who asked for it
 * @property {string[]} waits_for_ids
 * @property {number} more other open tasks
 * @property {{ task_id: string, title: string, headline: string | null,
 *   finished_at: string } | null} [last] the newest finished work
 * @property {{ label: string, starts_at: string | null } | null} [next]
 */

/**
 * @typedef {object} Handover somebody asked a colleague for something and still waits for it
 * @property {string} task_id
 * @property {string} title
 * @property {string} from_id
 * @property {string} to_id
 * @property {import('./tasks.js').TaskStatus} status
 */

/**
 * @typedef {object} Process work that several employees do together
 * @property {string} task_id
 * @property {string} name
 * @property {string | null} because
 * @property {string} leader_id
 * @property {import('./tasks.js').TaskStatus} status
 * @property {string} started_at
 * @property {{ task_id: string, title: string, member_id: string | null,
 *   status: import('./tasks.js').TaskStatus, kind: 'work' | 'job' | 'wait' | 'workflow',
 *   wait_event: string | null, remind_on: string | null, default_on: string | null }[]} steps
 */

/**
 * @typedef {object} Live
 * @property {MemberNow[]} members
 * @property {Handover[]} handovers
 * @property {Process[]} processes
 * @property {{ department_id: string, key: string, label: string,
 *   unit: 'money' | 'count' | 'days', value: number, note: string | null }[]} [rooms]
 * @property {PersonNow[]} [people] persons who have work
 * @property {{ a_id: string, b_id: string, times: number }[]} [worked_together]
 * @property {{ task_id: string, title: string, from_id: string, to_id: string, at: string,
 *   what: 'asked' | 'answered' }[]} [recent]
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * @param {string} companyId
 * @returns {Promise<Live>}
 */
export function getLive(companyId) {
  return api.get(`${base(companyId)}/org/live`)
}

/**
 * Listen to one company. The browser connects again by itself after a break, but not after a
 * refusal, for example while live updates are not available.
 * @param {string} companyId
 * @param {{ changed: (what: string[]) => void, alive: () => void,
 *   broken: (refused: boolean) => void }} on
 * @returns {() => void} stops listening
 */
export function openStream(companyId, on) {
  const source = new EventSource(`${API_BASE}${base(companyId)}/stream`)
  source.addEventListener('changed', (event) => on.changed(JSON.parse(event.data).what))
  source.addEventListener('ping', on.alive)
  source.addEventListener('error', () => on.broken(source.readyState === EventSource.CLOSED))
  return () => source.close()
}
