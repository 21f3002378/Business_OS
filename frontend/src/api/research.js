/** Vikram, the Researcher: which teams a business like this needs, from our research notes. */

import { api } from './client.js'

/**
 * @typedef {object} ResearchAnswer
 * @property {'working' | 'answered' | 'not_known' | 'needs_help'} state
 * @property {string[]} lines the answer, one sentence a line
 * @property {{ key: string, title: string }[]} teams the catalog teams the answer names
 * @property {string | null} reason why the work stopped, when it did
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/research`

/**
 * @param {string} companyId
 * @param {string} question
 * @returns {Promise<{ task_id: string }>}
 */
export function askVikram(companyId, question) {
  return api.post(`${base(companyId)}/ask`, { question })
}

/**
 * @param {string} companyId
 * @param {string} taskId
 * @returns {Promise<ResearchAnswer>}
 */
export function answerOfTask(companyId, taskId) {
  return api.get(`${base(companyId)}/answers/by-task/${encodeURIComponent(taskId)}`)
}
