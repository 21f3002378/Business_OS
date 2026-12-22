/** Tara answers questions about the numbers, and the sheets the owner keeps for her. */

import { api, API_BASE } from './client.js'

/**
 * @typedef {object} ChartSpec
 * @property {'line' | 'bar' | 'donut' | 'table'} type
 * @property {string} title
 * @property {string[]} labels
 * @property {{ label: string, values: number[], kind: 'actual' | 'guess', guess: boolean[] }[]} series
 * @property {string} unit money (whole paise), count, percent, hours, days
 */

/**
 * @typedef {object} AnalysisResult
 * @property {string} id
 * @property {number} seq
 * @property {string} question
 * @property {string} state answered, not_answerable or needs_help
 * @property {string | null} function
 * @property {{ key: string, label: string, kind: string }[]} table_columns
 * @property {Record<string, any>[]} table_rows
 * @property {ChartSpec} chart
 * @property {string[]} sentences
 * @property {boolean} plain code wrote the sentences
 * @property {string} language
 * @property {string} created_at
 */

/**
 * @typedef {object} Sheet
 * @property {string} id
 * @property {number} seq
 * @property {string} name
 * @property {string} file_name
 * @property {number} row_count
 * @property {string} state active or archived
 * @property {{ key: string, label: string, kind: string }[]} columns
 */

/**
 * @typedef {object} SheetLook
 * @property {string} file_name
 * @property {string | null} sheet
 * @property {string[]} sheet_names
 * @property {{ key: string, label: string, kind: string, allowed: string[] }[]} columns
 * @property {any[][]} rows
 * @property {number} row_count
 * @property {string[]} problems
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/analysis`

/**
 * @param {string} companyId
 * @param {string} question
 * @returns {Promise<{ task_id: string }>}
 */
export function askTara(companyId, question) {
  return api.post(`${base(companyId)}/ask`, { question })
}

/**
 * @param {string} companyId
 * @param {{ limit?: number, before?: number }} [more]
 * @returns {Promise<{ results: AnalysisResult[] }>}
 */
export function listResults(companyId, { limit = 10, before } = {}) {
  const query = new URLSearchParams({ limit: String(limit) })
  if (before) query.set('before', String(before))
  return api.get(`${base(companyId)}/results?${query}`)
}

/**
 * @param {string} companyId
 * @param {string} taskId
 * @returns {Promise<{ result: AnalysisResult | null }>}
 */
export function resultOfTask(companyId, taskId) {
  return api.get(`${base(companyId)}/results/by-task/${encodeURIComponent(taskId)}`)
}

/** @param {string} companyId @returns {Promise<{ examples: string[] }>} */
export function listExamples(companyId) {
  return api.get(`${base(companyId)}/examples`)
}

/**
 * The address of the Excel file (the browser sends the session cookie).
 * @param {string} companyId
 * @param {string} resultId
 */
export function excelUrl(companyId, resultId) {
  return `${API_BASE}${base(companyId)}/results/${encodeURIComponent(resultId)}/xlsx`
}

/**
 * A file as text the server can read back (base64, no multipart).
 * @param {File} file
 * @returns {Promise<string>}
 */
export async function fileAsText(file) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let binary = ''
  for (let at = 0; at < bytes.length; at += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(at, at + 0x8000))
  }
  return btoa(binary)
}

/**
 * What would be saved. Nothing is saved.
 * @param {string} companyId
 * @param {{ file_name: string, content_base64: string, sheet?: string | null }} body
 * @returns {Promise<SheetLook>}
 */
export function lookAtSheet(companyId, body) {
  return api.post(`${base(companyId)}/sheets/look`, body)
}

/**
 * @param {string} companyId
 * @param {{ file_name: string, content_base64: string, sheet?: string | null, name: string, kinds?: Record<string, string> }} body
 * @returns {Promise<Sheet>}
 */
export function saveSheet(companyId, body) {
  return api.post(`${base(companyId)}/sheets`, body)
}

/** @param {string} companyId @returns {Promise<{ sheets: Sheet[] }>} */
export function listSheets(companyId) {
  return api.get(`${base(companyId)}/sheets`)
}

/** @param {string} companyId @param {string} sheetId @returns {Promise<Sheet>} */
export function putSheetAway(companyId, sheetId) {
  return api.post(`${base(companyId)}/sheets/${encodeURIComponent(sheetId)}/archive`, {})
}

/**
 * The cards of the newest price check, or none yet.
 * @param {string} companyId
 * @returns {Promise<{ result: Record<string, any> | null }>}
 */
export function latestPriceCheck(companyId) {
  return api.get(`${base(companyId)}/price-check`)
}
