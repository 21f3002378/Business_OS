/** The company's own order form (S31-01), for its owner. */

import { api } from '@/api/client.js'

/**
 * @typedef {{key: string, label: string, kind: string, required?: boolean, options?: string[], hint?: string}} FormField
 * @typedef {{key: string, title: string, version: number, fields: FormField[]}} OrderForm
 */

/** @returns {Promise<OrderForm>} */
export const getOrderForm = (/** @type {string} */ companyId) =>
  api.get(`/companies/${encodeURIComponent(companyId)}/forms/order`)
