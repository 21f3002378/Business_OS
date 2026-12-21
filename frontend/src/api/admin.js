/** The control room. Only an admin who gave the code gets any answer; all others get 404. */

import { api } from './client.js'

export const adminSession = () => api.get('/admin/session')
/** @param {string} code */
export const verifyCode = (code) => api.post('/admin/verify', { code })
export const closeRoom = () => api.post('/admin/close', {})
export const getEverything = () => api.get('/admin/everything')
export const getOwners = () => api.get('/admin/owners')
export const getCompanies = () => api.get('/admin/companies')
export const getModels = () => api.get('/admin/models')
export const getWishes = () => api.get('/admin/wishes')
export const getRequests = () => api.get('/admin/requests')
export const getSettings = () => api.get('/admin/settings')
export const getLog = () => api.get('/admin/log')
export const getErrors = () => api.get('/admin/errors')
export const getWrongResults = (/** @type {string} */ role = '') =>
  api.get(`/admin/wrong-results${role ? `?role=${encodeURIComponent(role)}` : ''}`)
/** One owner with their companies (names and kinds only) and the book of credits. */
export const getOwner = (/** @type {number} */ userId) => api.get(`/admin/owners/${userId}`)

/**
 * @param {string} key
 * @param {boolean | number | string} value
 */
export const putSetting = (key, value) =>
  api.put(`/admin/settings/${encodeURIComponent(key)}`, { value })

/**
 * "Paid, add credits". The same request id twice counts once.
 * @param {number} userId
 * @param {{ credits: number, note: string, request_id: string }} body
 */
export const addCredits = (userId, body) => api.post(`/admin/owners/${userId}/credits`, body)

/**
 * A limit of AI calls a day for one owner, and "more for a while". Replaces all three values.
 * @param {number} userId
 * @param {{ calls_a_day: number | null, bonus: number | null, bonus_until: string | null }} body
 */
export const putOwnerLimit = (userId, body) => api.put(`/admin/owners/${userId}/limit`, body)

/** A new owner login and the one-time link (48 hours) in which the owner chooses the password. */
export const makeOwner = (/** @type {string} */ email) => api.post('/admin/owners', { email })
export const ownerPasswordLink = (/** @type {number} */ userId) =>
  api.post(`/admin/owners/${userId}/password-link`, {})
export const blockOwner = (/** @type {number} */ userId) =>
  api.post(`/admin/owners/${userId}/block`, {})
export const unblockOwner = (/** @type {number} */ userId) =>
  api.post(`/admin/owners/${userId}/unblock`, {})
/** Calls, tokens and cost of one company, by employee and department. */
export const getCompanyUse = (/** @type {string} */ companyId) =>
  api.get(`/admin/use/${encodeURIComponent(companyId)}`)
