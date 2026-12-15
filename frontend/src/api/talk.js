/** The talk of the owner with the head of the company. */

import { api, withQuery } from './client.js'

/**
 * @typedef {object} Source where the owner can check it
 * @property {string} label
 * @property {string} to a page of the app
 */

/**
 * @typedef {object} Offer a button under an answer; nothing starts without the click
 * @property {string} key
 * @property {string} label
 * @property {'work' | 'page' | 'hire'} kind
 * @property {string | null} member_id who is asked, for work
 * @property {string | null} type which work
 * @property {string | null} to the page
 */

/**
 * @typedef {object} TalkMessage
 * @property {string} id
 * @property {number} seq
 * @property {'owner' | 'head'} by
 * @property {string} text
 * @property {string} at
 * @property {string[]} looked_at
 * @property {Source[]} sources
 * @property {Offer[]} offers
 * @property {string} unknown what the head does not know
 * @property {string | null} remember something that can be kept as a note
 * @property {'ai' | 'code' | null} words_by
 * @property {string | null} language
 */

/**
 * @typedef {object} Talk
 * @property {{ member_id: string, name: string, title: string } | null} head
 * @property {TalkMessage[]} messages the oldest first
 * @property {boolean} more there are older ones
 * @property {{ task_id: string, looked_at: string[] } | null} answering
 * @property {boolean} can_ask
 * @property {string | null} why_not
 * @property {{ key: string, text: string }[]} ready questions answered without AI
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/talk`

/**
 * @param {string} companyId
 * @param {number} [before] only messages older than this one's seq
 * @returns {Promise<Talk>}
 */
export function getTalk(companyId, before) {
  return api.get(withQuery(base(companyId), { before: before && String(before) }))
}

/**
 * The same `requestId` twice is one message.
 * @param {string} companyId
 * @param {{ text: string, requestId: string }} question
 * @returns {Promise<TalkMessage>}
 */
export function say(companyId, { text, requestId }) {
  return api.post(base(companyId), { text, request_id: requestId })
}

/**
 * @param {string} companyId
 * @param {{ key: string, requestId: string }} question
 * @returns {Promise<TalkMessage>} the answer
 */
export function askReady(companyId, { key, requestId }) {
  return api.post(`${base(companyId)}/ready`, { key, request_id: requestId })
}

/** @param {string} companyId */
export function forgetTalk(companyId) {
  return api.delete(base(companyId))
}

/**
 * @param {string} companyId
 * @returns {Promise<{ notes: { id: string, text: string, at: string }[] }>}
 */
export function getNotes(companyId) {
  return api.get(`${base(companyId)}/notes`)
}

/** @param {string} companyId @param {string} text */
export function addNote(companyId, text) {
  return api.post(`${base(companyId)}/notes`, { text })
}

/** @param {string} companyId @param {string} noteId */
export function deleteNote(companyId, noteId) {
  return api.delete(`${base(companyId)}/notes/${encodeURIComponent(noteId)}`)
}
