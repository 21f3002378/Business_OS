/** Company workspaces, templates and the org chart. */

import { api } from './client.js'

/**
 * @typedef {object} Template
 * @property {string} key
 * @property {number} version
 * @property {string} name
 * @property {string} description
 */

/**
 * @typedef {object} Company
 * @property {string} id
 * @property {string} name
 * @property {string} template_key
 * @property {number} template_version
 * @property {boolean} is_sample
 * @property {string[]} packs
 * @property {string} timezone
 * @property {string} currency
 * @property {'owner' | 'staff'} role the current user's role in this company
 * @property {string} created_at ISO 8601
 * @property {string | null} archived_at ISO 8601
 */

/**
 * @typedef {object} OrgDepartment
 * @property {string} id
 * @property {string | null} key
 * @property {string} name
 * @property {string | null} parent_id
 * @property {number} sort_order
 */

/**
 * @typedef {object} OrgMember
 * @property {string} id
 * @property {'ai' | 'human'} kind
 * @property {string | null} role_key
 * @property {string} display_name
 * @property {string} title
 * @property {string | null} department_id
 * @property {string | null} reports_to_id
 * @property {string} status
 */

/** @typedef {{ source: string, target: string, kind: 'reports_to' }} OrgEdge */

/**
 * @typedef {object} OrgGraph
 * @property {string} company_id
 * @property {OrgDepartment[]} departments
 * @property {OrgMember[]} members
 * @property {{ id: string, display_name: string, title: string }[]} former who was let go; their
 *   names still stand on the work they did
 * @property {OrgEdge[]} edges
 * @property {string[]} lines what the business does, if it was described
 * @property {{ title: string, text: string }[]} limits what no AI employee may ever do here
 * @property {ProcessPlan[]} processes
 */

/**
 * How a process goes, also when it is not running now.
 * @typedef {object} ProcessPlan
 * @property {string} key
 * @property {string} name
 * @property {string[]} starts_when empty if somebody has to start it
 * @property {{ number: number, member_id: string, title: string }[]} steps the same number: at the
 *   same time. Who leads it comes last
 */

/** @returns {Promise<Template[]>} */
export async function listTemplates() {
  const data = await api.get('/templates')
  return data.templates
}

/**
 * Create a company from a template. The caller becomes its owner.
 * @param {{ name: string, templateKey: string, isSample: boolean }} input
 * @returns {Promise<Company>}
 */
export function createCompany({ name, templateKey, isSample }) {
  return api.post('/companies', { name, template_key: templateKey, is_sample: isSample })
}

/**
 * @param {string} companyId
 * @returns {Promise<Company>}
 */
export function getCompany(companyId) {
  return api.get(`/companies/${encodeURIComponent(companyId)}`)
}

/**
 * Hide a company and stop its employees. Nothing is deleted.
 * @param {string} companyId
 * @returns {Promise<Company>}
 */
export function archiveCompany(companyId) {
  return api.post(`/companies/${encodeURIComponent(companyId)}/archive`)
}

/**
 * Bring an archived company back.
 * @param {string} companyId
 * @returns {Promise<Company>}
 */
export function restoreCompany(companyId) {
  return api.post(`/companies/${encodeURIComponent(companyId)}/restore`)
}

/**
 * @param {string} companyId
 * @returns {Promise<OrgGraph>}
 */
export function getOrgGraph(companyId) {
  return api.get(`/companies/${encodeURIComponent(companyId)}/org/graph`)
}

/** Where the owner downloads all the data of a company (a zip of CSV files). */
export const exportUrl = (companyId) => `/api/v1/companies/${encodeURIComponent(companyId)}/export`

/**
 * Delete everything of a company. Needs the exact name; it cannot be undone.
 * @param {string} companyId
 * @param {string} name the company name, typed by the owner
 * @returns {Promise<{deleted: boolean, rows: number}>}
 */
export function deleteEverything(companyId, name) {
  return api.post(`/companies/${encodeURIComponent(companyId)}/delete-everything`, { name })
}
