/** The first steps of a new company, and adding a customer or a seller by hand. Owner only. */

import { api } from './client.js'

/**
 * @typedef {object} FirstSteps
 * @property {boolean} active false for a company that has no list, or hid it
 * @property {'start' | 'runs' | null} stage
 * @property {Record<string, string>} stages
 * @property {{ key: string, title: string, help: string, page: string, done: boolean }[]} steps
 * @property {{ key: string, title: string, help: string, page: string, done: boolean } | null} next
 * @property {string} needs
 * @property {string} stops
 * @property {boolean} started
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}`

/** @param {string} companyId @returns {Promise<FirstSteps>} */
export const getFirstSteps = (companyId) => api.get(`${base(companyId)}/first-steps`)

/** @param {string} companyId @param {'start' | 'runs'} stage @returns {Promise<FirstSteps>} */
export const chooseStage = (companyId, stage) =>
  api.put(`${base(companyId)}/first-steps/stage`, { stage })

/** @param {string} companyId @param {{ needs?: string, stops?: string }} body @returns {Promise<FirstSteps>} */
export const sayFirstSteps = (companyId, body) =>
  api.put(`${base(companyId)}/first-steps/answers`, body)

/** @param {string} companyId @returns {Promise<FirstSteps>} */
export const startedFirstSteps = (companyId) =>
  api.post(`${base(companyId)}/first-steps/started`, {})

/** @param {string} companyId @returns {Promise<FirstSteps>} */
export const hideFirstSteps = (companyId) => api.post(`${base(companyId)}/first-steps/hide`, {})

/**
 * @param {string} companyId
 * @param {{ kind: 'customer' | 'supplier', name: string, phone?: string }} body
 */
export const addContact = (companyId, body) => api.post(`${base(companyId)}/contacts`, body)
