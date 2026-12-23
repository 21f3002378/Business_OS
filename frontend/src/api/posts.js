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
 * @property {boolean} [person_only] only a person can hold it
 * @property {string[]} [tested] the exam of each work, in words
 * @property {number} [credits_a_month] for what runs by itself
 * @property {boolean} [offered_as_ai] false until its exams are passed
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/posts`

/**
 * @param {string} companyId
 * @returns {Promise<{ posts: Post[] }>}
 */
export const listPosts = (companyId) => api.get(base(companyId))

/** A proposal of the CEO's weekly look that this press answers (S45-06), only when there is one. */
const answering = (proposalId) => (proposalId ? { proposal_id: proposalId } : {})

/**
 * @param {string} companyId
 * @param {string} key
 * @param {string} [name]
 * @param {string} [proposalId]
 * @returns {Promise<Post>}
 */
export const addAiPost = (companyId, key, name, proposalId) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/ai`, {
    name: name || null,
    ...answering(proposalId),
  })

/**
 * @param {string} companyId
 * @param {string} key
 * @param {string} name the person's name
 * @param {string} [proposalId]
 * @returns {Promise<Post>}
 */
export const markPerson = (companyId, key, name, proposalId) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/person`, {
    name,
    ...answering(proposalId),
  })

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
