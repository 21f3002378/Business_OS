/** The posts of the company: who holds each one, and adding or taking away (D124). */

import { api } from './client.js'

/**
 * @typedef {object} Post
 * @property {string} key
 * @property {string} title
 * @property {string} name the name an AI employee would get
 * @property {string} department
 * @property {string} does what the post does, in a sentence
 * @property {string[]} stops_without what waits while nobody holds the post
 * @property {boolean} must only the CEO
 * @property {'ai' | 'human' | null} holder
 * @property {string | null} member_id
 * @property {string | null} holder_name
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/posts`

/**
 * @param {string} companyId
 * @returns {Promise<{ posts: Post[] }>}
 */
export const listPosts = (companyId) => api.get(base(companyId))

/**
 * @param {string} companyId
 * @param {string} key
 * @param {string} [name]
 * @returns {Promise<Post>}
 */
export const addAiPost = (companyId, key, name) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/ai`, { name: name || null })

/**
 * @param {string} companyId
 * @param {string} key
 * @param {string} name the person's name
 * @returns {Promise<Post>}
 */
export const markPerson = (companyId, key, name) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/person`, { name })

/**
 * @param {string} companyId
 * @param {string} key
 * @returns {Promise<Post>}
 */
export const removePost = (companyId, key) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/remove`, {})

/**
 * "Try it first": a practice run of the post's work, which saves nothing.
 * @param {string} companyId
 * @param {string} key
 * @returns {Promise<{ task_id: string }>}
 */
export const tryPost = (companyId, key) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/practice`, {})

/**
 * "Add these": the ticked rows of a team card. The same `group_id` counts once.
 * @param {string} companyId
 * @param {{ group_id: string, rows: object[] }} body
 * @returns {Promise<{ added: { id: string, name: string }[] }>}
 */
export const addTeam = (companyId, body) =>
  api.post(`/companies/${encodeURIComponent(companyId)}/team-plan`, body)
