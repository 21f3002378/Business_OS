/** What the AI did in a company, its budget, and what runs by itself (sprint 23). */

import { api } from './client.js'

const base = (/** @type {string} */ companyId) => `/companies/${encodeURIComponent(companyId)}`

/** @param {string} companyId */
export const getUse = (companyId) => api.get(`${base(companyId)}/use`)
export const getLoginUse = () => api.get('/wallet/use')

/**
 * @param {string} companyId
 * @param {number | null} credits null: no budget
 */
export const putBudget = (companyId, credits) =>
  api.put(`${base(companyId)}/budget`, { monthly_credits: credits })

/** @param {string} companyId */
export const getRecipes = (companyId) => api.get(`${base(companyId)}/recipes`)

/**
 * @param {string} companyId
 * @param {string} key
 * @param {boolean} enabled
 */
export const putRecipe = (companyId, key, enabled) =>
  api.put(`${base(companyId)}/recipes/${encodeURIComponent(key)}`, { enabled })

/** @param {string} companyId */
export const getFollowUpDays = (companyId) => api.get(`${base(companyId)}/client-work/follow-up-days`)

/**
 * @param {string} companyId
 * @param {number} days
 */
export const putFollowUpDays = (companyId, days) =>
  api.put(`${base(companyId)}/client-work/follow-up-days`, { days })
