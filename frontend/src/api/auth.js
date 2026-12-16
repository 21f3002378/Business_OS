/** Login, logout and the current user. */

import { api } from './client.js'

/** @typedef {{ id: number, email: string, language?: 'en' | 'hi' }} User */

/**
 * @typedef {object} Membership
 * @property {string} company_id
 * @property {string} company_name
 * @property {'owner' | 'staff'} role
 * @property {boolean} is_sample
 * @property {string[]} packs features this company uses, for example "inventory"
 * @property {boolean} archived put away: hidden, and its employees do nothing
 */

/**
 * A company that the user described and did not create yet.
 * @typedef {{ company_id: string, description: string, is_sample: boolean, started_at: string }} Draft
 */

/** @typedef {{ user: User, is_admin: boolean, notice: string, memberships: Membership[], drafts: Draft[] }} Me */

/**
 * The logged-in user and their companies. Rejects with status 401 when logged out.
 * @returns {Promise<Me>}
 */
export function getMe() {
  return api.get('/me')
}

/**
 * Start a session. Sets the session cookie and the XSRF-TOKEN cookie.
 * @param {string} email
 * @param {string} password
 * @returns {Promise<{ user: User }>}
 */
export function login(email, password) {
  return api.post('/auth/login', { email, password })
}

/**
 * The language of the daily pages for this login.
 * @param {'en' | 'hi'} language
 * @returns {Promise<User>}
 */
export function setLanguage(language) {
  return api.put('/me/language', { language })
}

/** @returns {Promise<unknown>} */
export function logout() {
  return api.post('/auth/logout')
}

export const registrationOpen = () => api.get('/register/open')
/** @param {{ email: string, password: string }} body */
export const registerOwner = (body) => api.post('/register', body)
