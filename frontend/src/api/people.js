/** People in the company, the links that bring them in, and the work they are given. */

import { api } from './client.js'

/**
 * @typedef {object} Person
 * @property {string} id
 * @property {string} name
 * @property {string} title
 * @property {string | null} department_id
 * @property {string | null} reports_to_id
 * @property {string[]} skills
 * @property {string} status
 * @property {boolean} has_login only the owner is told
 * @property {string | null} open_link "staff" or "password" while a link still works
 */

/**
 * @typedef {object} PersonWork
 * @property {string} id
 * @property {string} title
 * @property {string} status given, started, handed_in, sent_back, done or cancelled
 * @property {string} person_id
 * @property {string} person_name
 * @property {string} created_at
 * @property {{ step: string, text: string, at: string }[]} notes
 * @property {string[]} may the steps that this user may take now
 * @property {string | null} [due_on] the last day, when the work has one
 * @property {boolean} [late] the last day is past and the work is not finished
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/**
 * @param {string} companyId
 * @returns {Promise<{ people: Person[] }>}
 */
export function listPeople(companyId) {
  return api.get(`${base(companyId)}/people`)
}

/**
 * @param {string} companyId
 * @param {{ name: string, title: string, department_id?: string | null, reports_to_id?: string | null, skills?: string[] }} body
 * @returns {Promise<Person>}
 */
export function addPerson(companyId, body) {
  return api.post(`${base(companyId)}/people`, body)
}

/**
 * Adds the people of a card, all or none. The same `group_id` twice adds them once.
 * @param {string} companyId
 * @param {{ group_id: string, department_id?: string | null, people: { title: string, name: string, skills: string[] }[] }} body
 * @returns {Promise<{ people: Person[], already: boolean }>}
 */
export function addPeople(companyId, body) {
  return api.post(`${base(companyId)}/people/many`, body)
}

/**
 * @param {string} companyId
 * @param {string} personId
 * @param {Record<string, unknown>} body only what changes
 * @returns {Promise<Person>}
 */
export function changePerson(companyId, personId, body) {
  return api.post(`${base(companyId)}/people/${encodeURIComponent(personId)}`, body)
}

/**
 * @param {string} companyId
 * @param {string} personId
 * @param {'leave' | 'remove-login' | 'cancel-link'} what
 */
export function personAction(companyId, personId, what) {
  return api.post(`${base(companyId)}/people/${encodeURIComponent(personId)}/${what}`, {})
}

/**
 * A link, shown once. Put `path` after the address of the app.
 * @param {string} companyId
 * @param {string} personId
 * @param {'invite' | 'password-link'} kind
 * @returns {Promise<{ path: string, expires_in_days: number }>}
 */
export function makeLink(companyId, personId, kind) {
  return api.post(`${base(companyId)}/people/${encodeURIComponent(personId)}/${kind}`, {})
}

/**
 * @param {string} token
 * @returns {Promise<{ kind: string, company_name: string | null, person_name: string | null, email: string | null }>}
 */
export function lookAtLink(token) {
  return api.post('/invitations/look', { token })
}

/**
 * @param {{ token: string, email?: string, password?: string }} body
 */
export function acceptLink(body) {
  return api.post('/invitations/accept', body)
}

/**
 * @param {string} companyId
 * @returns {Promise<{ person_id: string | null, mine: PersonWork[], to_check: PersonWork[] }>}
 */
export function getMyWork(companyId) {
  return api.get(`${base(companyId)}/my-work`)
}

/**
 * @param {string} companyId
 * @param {string} personId
 * @returns {Promise<PersonWork[]>}
 */
export function getWorkOf(companyId, personId) {
  return api.get(`${base(companyId)}/people/${encodeURIComponent(personId)}/work`)
}

/**
 * @param {string} companyId
 * @param {string} personId
 * @param {{ title: string, note?: string }} body
 * @returns {Promise<PersonWork>}
 */
export function giveWork(companyId, personId, body) {
  return api.post(`${base(companyId)}/people/${encodeURIComponent(personId)}/work`, body)
}

/**
 * @param {string} companyId
 * @param {string} taskId
 * @param {'start' | 'hand_in' | 'accept' | 'send_back' | 'take_back'} step
 * @param {string} [note]
 * @returns {Promise<PersonWork>}
 */
export function takeStep(companyId, taskId, step, note, link) {
  return api.post(`${base(companyId)}/person-work/${encodeURIComponent(taskId)}/${step}`, {
    note,
    link,
  })
}

/**
 * The person ticks the points of their own list for a piece of a job. Saved at once.
 * @param {string} companyId
 * @param {string} taskId
 * @param {Record<string, boolean>} ticks
 */
export function setTicks(companyId, taskId, ticks) {
  return api.put(
    `${base(companyId)}/person-work/${encodeURIComponent(taskId)}/ticks`,
    { ticks },
  )
}

/**
 * @typedef {object} AttendanceDay
 * @property {string} member_id
 * @property {string} name
 * @property {string} title
 * @property {'present' | 'absent' | 'half_day' | 'leave' | null} kind
 * @property {string} note
 * @property {boolean} may_set
 */

/**
 * Today: me, and the people below me (the owner sees everybody).
 * @param {string} companyId
 * @returns {Promise<{ day: string, me: string | null, people: AttendanceDay[] }>}
 */
export function getAttendance(companyId) {
  return api.get(`${base(companyId)}/attendance`)
}

/**
 * @param {string} companyId
 * @param {string} memberId
 * @param {'present' | 'absent' | 'half_day' | 'leave'} kind
 * @param {string} [note]
 */
export function setAttendance(companyId, memberId, kind, note) {
  return api.put(`${base(companyId)}/attendance/${encodeURIComponent(memberId)}`, { kind, note })
}
