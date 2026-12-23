/**
 * Versions of the company's own definitions (sprint 47, D300 to D304): its own copies of step
 * lists, checklists and text plans, its own versions of workflows, and the history of every
 * version with **Go back**. Owner only: a staff login gets 403, another company 404 (D311).
 * Every refusal is a 422 with a sentence for the owner ("This is the version in use.").
 */

import { api } from './client.js'

const base = (/** @type {string} */ companyId) => `/companies/${encodeURIComponent(companyId)}`
const part = (/** @type {string} */ text) => encodeURIComponent(text)

/** @typedef {'steps' | 'checklist' | 'text'} ListKind */
/** @typedef {'post' | 'workflow' | 'steps' | 'checklist' | 'text' | 'form'} DefinitionKind */

/**
 * A step list, checklist or text plan the company uses or owns.
 * @typedef {object} OwnList
 * @property {ListKind} kind
 * @property {string} kind_label "Checklist", in the user's language
 * @property {string} key
 * @property {string} title
 * @property {number} version the version in use
 * @property {string} state
 * @property {boolean} as_it_came the file's words
 * @property {boolean} yours the company has its own copy
 * @property {string} label "Version 2, yours" or "Version 1, as it came"
 * @property {string[]} used_by the titles of the posts that read it
 */

/**
 * One list for its editor.
 * @typedef {OwnList & {
 *   body: Record<string, any>,
 *   locked: string[],
 *   locked_label: string,
 *   fields: Record<string, string>,
 *   bounds: Record<string, number | number[]>,
 * }} OneList
 * `locked`: keys of checklist points the app checks (shown, never changed); `fields`: the
 * editor's labels in the user's language; `bounds`: the limits of each value.
 */

/**
 * @typedef {object} WorkflowStep
 * @property {string} key
 * @property {string} kind "work", "job", "wait" or "call"
 * @property {number} number steps with the same number happen at the same time
 * @property {string} name
 * @property {string} line the step in plain words
 * @property {boolean} optional may be switched off
 * @property {boolean} off
 * @property {string[]} after the steps it waits for now
 * @property {string[]} fixed_after the waits its file set: never removed
 */

/**
 * @typedef {object} WorkflowSetting
 * @property {string} key
 * @property {string} label "Follow up after"
 * @property {'days' | 'count'} unit
 * @property {string} unit_label "days"; empty for a count
 * @property {number} lowest
 * @property {number} highest
 * @property {number} default
 * @property {number} value the value in use
 */

/**
 * A workflow in plain words.
 * @typedef {object} WorkflowCard
 * @property {string} key
 * @property {string} title
 * @property {number} version
 * @property {boolean} as_it_came
 * @property {string} label "Version 2, yours" or "Version 1, as it came"
 * @property {boolean} enabled false: it waits for a post
 * @property {string[]} starts_when
 * @property {WorkflowStep[]} steps in their order
 * @property {string} lead the leader's line, last, with the result
 * @property {WorkflowSetting[]} settings
 * @property {string[]} switchable keys of the steps that may be switched off
 */

/**
 * What the owner changes in a workflow. Each part may be left out.
 * @typedef {object} WorkflowValues
 * @property {Record<string, number>} [settings]
 * @property {string[]} [off] every step that is off
 * @property {Record<string, string[]>} [waits] for each step, the waits the owner adds
 */

/**
 * One version in a history, newest first.
 * @typedef {object} HistoryLine
 * @property {number} version
 * @property {string} state
 * @property {string} state_label "In use", "Older version" ...
 * @property {string} label "Version 3, yours"
 * @property {boolean} as_it_came
 * @property {boolean} in_use
 * @property {number | null} made_by
 * @property {boolean} made_by_you
 * @property {string | null} made_on null for a file never changed
 * @property {string | null} based_on
 * @property {string[]} change what changed, in the user's language
 * @property {{ right: number, tried: number, dangerous?: number, on?: string } | null} exam
 */

/** @typedef {{ kind: string, key: string, history: HistoryLine[] }} History */

/**
 * @typedef {object} WentBack
 * @property {string} kind
 * @property {string} key
 * @property {number | null} from_version
 * @property {number} to_version
 * @property {number} new_version
 */

// --- Lists ---------------------------------------------------------------------------------------

/**
 * @param {string} companyId
 * @returns {Promise<{ lists: OwnList[] }>}
 */
export const getOwnLists = (companyId) => api.get(`${base(companyId)}/lists/own`)

/**
 * @param {string} companyId
 * @param {ListKind} kind
 * @param {string} key
 * @returns {Promise<OneList>}
 */
export const getList = (companyId, kind, key) =>
  api.get(`${base(companyId)}/lists/${part(kind)}/${part(key)}`)

/**
 * **Make your own copy**: the file as the company's version 1. 409 when there is one.
 * @param {string} companyId
 * @param {ListKind} kind
 * @param {string} key
 * @returns {Promise<OneList>}
 */
export const copyList = (companyId, kind, key) =>
  api.post(`${base(companyId)}/lists/${part(kind)}/${part(key)}/copy`, {})

/**
 * **Save**: the next version. A list given is the whole new list; an entry without a key is new.
 * @param {string} companyId
 * @param {ListKind} kind
 * @param {string} key
 * @param {Record<string, any>} values
 * @returns {Promise<OneList>}
 */
export const changeList = (companyId, kind, key, values) =>
  api.put(`${base(companyId)}/lists/${part(kind)}/${part(key)}`, { values })

/**
 * A text plan of the company's own, from the plain template.
 * @param {string} companyId
 * @param {string} title
 * @param {Record<string, any>} [values]
 * @returns {Promise<OneList>}
 */
export const newTextPlan = (companyId, title, values = {}) =>
  api.post(`${base(companyId)}/lists/text`, { title, values })

// --- Workflows -----------------------------------------------------------------------------------

/**
 * @param {string} companyId
 * @returns {Promise<{ workflows: WorkflowCard[] }>}
 */
export const getWorkflows = (companyId) => api.get(`${base(companyId)}/workflows`)

/**
 * What would change with these values. Saves nothing.
 * @param {string} companyId
 * @param {string} key
 * @param {WorkflowValues} values
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<{ lines: string[], problems: string[] }>}
 */
export const previewWorkflow = (companyId, key, values, options) =>
  api.post(`${base(companyId)}/workflows/${part(key)}/preview`, { values }, options)

/**
 * **Save as version N**. Runs started before keep theirs.
 * @param {string} companyId
 * @param {string} key
 * @param {WorkflowValues} values
 * @returns {Promise<{ version: number, workflow: WorkflowCard }>}
 */
export const saveWorkflowVersion = (companyId, key, values) =>
  api.post(`${base(companyId)}/workflows/${part(key)}/versions`, { values })

// --- History and Go back -------------------------------------------------------------------------

/**
 * @param {string} companyId
 * @param {DefinitionKind} kind
 * @param {string} key
 * @returns {Promise<History>}
 */
export const getHistory = (companyId, kind, key) =>
  api.get(`${base(companyId)}/definitions/${part(kind)}/${part(key)}/history`)

/**
 * **Go back to version N**: a new version with the words of N.
 * @param {string} companyId
 * @param {DefinitionKind} kind
 * @param {string} key
 * @param {number} version
 * @returns {Promise<WentBack>}
 */
export const goBack = (companyId, kind, key, version) =>
  api.post(`${base(companyId)}/definitions/${part(kind)}/${part(key)}/go-back`, { version })
