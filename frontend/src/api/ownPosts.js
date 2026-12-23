/**
 * Your own post (sprint 47, S47-06 to S47-09, D305, D306): the form, **Save** (a draft version),
 * **Test with my examples** (its price first), **Add as AI (on probation)** and **Use this
 * version**. Owner only: a staff login gets 403, another company 404 (D311). Every refusal comes
 * with a sentence for the owner ("Write at least 5 examples first.").
 */

import { api, withQuery } from './client.js'

const base = (/** @type {string} */ companyId) =>
  `/companies/${encodeURIComponent(companyId)}/own-posts`
const one = (/** @type {string} */ companyId, /** @type {string} */ key) =>
  `${base(companyId)}/${encodeURIComponent(key)}`
const version = (/** @type {string} */ companyId, /** @type {string} */ key, /** @type {number} */ v) =>
  `${one(companyId, key)}/versions/${encodeURIComponent(String(v))}`

/** @typedef {'ab.sort' | 'ab.write' | 'ab.fill_form' | 'ab.check' | 'ab.answer'} AbilityKey */

/**
 * A kind of work the owner may give his post, measured once by our exams.
 * @typedef {object} OwnAbility
 * @property {AbilityKey} key
 * @property {string} label "Sort a message", in the user's language
 * @property {string} help one line of what it does
 * @property {'sort' | 'must_say' | 'values' | 'points'} answer the shape of an example's right answer
 * @property {string | null} tested "Tested: 19 of 20" from our exams
 */

/**
 * @typedef {object} Boss
 * @property {string} member_id
 * @property {string} name
 * @property {string} title
 */

/**
 * A checklist point the form shows; one the app checks itself is `by_app`.
 * @typedef {{ key: string, text: string, by_app: boolean }} ChecklistPoint
 */

/**
 * What the form offers.
 * @typedef {object} OwnPostForm
 * @property {OwnAbility[]} abilities
 * @property {{ key: string, name: string, reports_to: Boss }[]} departments the fixed list (D60)
 * @property {{ key: string, label: string }[]} schedules
 * @property {import('./definitions.js').OwnList[]} plans text plans, ours and yours
 * @property {(import('./definitions.js').OwnList & { points: ChecklistPoint[] })[]} checklists
 * @property {{ key: string, title: string, fields: { key: string, label: string }[] }[]} forms
 * @property {Record<string, number | number[]>} bounds
 * @property {string} reads_only "It reads only these and the message you give it."
 * @property {number} price the credits a test costs
 * @property {string} price_line
 */

/**
 * One sort of a sort work. `key` is made by code when it is saved.
 * @typedef {{ key?: string, label: string, means: string, to_owner: boolean }} OwnSort
 */

/**
 * One kind of work of the post. Settings by ability: sort `{sorts}`, write `{plan,
 * plan_version?}`, fill a form `{form}`, check `{checklist, checklist_version?}`, answer
 * `{longest}`.
 * @typedef {{ ability: AbilityKey, title: string, settings: Record<string, any> }} OwnWork
 */

/**
 * An example and its right answer, one for each work in its order. Sort `{sort}`; write
 * `{must_say, never_say}`; fill a form `{values, missing}`; check `{points}`; answer
 * `{must_say, never_say, not_known}`.
 * @typedef {{ text: string, right: Record<string, any>[] }} OwnExample
 */

/**
 * The design the form makes. No code: choices from lists and the owner's words.
 * @typedef {object} OwnPostDesign
 * @property {string} title
 * @property {string} does
 * @property {string} department
 * @property {OwnWork[]} works 1 to 3
 * @property {{ from: number, to: number } | null} then a written reply after a sort
 * @property {string[]} lines up to 10
 * @property {string[]} never up to 5
 * @property {string | null} schedule
 * @property {number} credits_a_month 0: no cap of its own
 * @property {OwnExample[]} examples
 */

/**
 * The result of a test with the owner's examples.
 * @typedef {object} ExamResult
 * @property {number} right
 * @property {number} tried
 * @property {number} dangerous
 * @property {string} on
 * @property {string} [model]
 * @property {string[]} lines "Example 3: wrong: it sorted this as an order, you said a price question."
 * @property {boolean} [passed]
 */

/**
 * One version of an own post for its page.
 * @typedef {object} OwnPostCard
 * @property {string} key
 * @property {number} version the version shown
 * @property {number} newest_version
 * @property {number | null} in_use_version
 * @property {'draft' | 'probation' | 'active' | 'retired'} state
 * @property {string} state_label
 * @property {OwnPostDesign} design as code keeps it: sort keys, pinned list versions
 * @property {ExamResult | null} exam
 * @property {string} exam_line "Passed: 5 of 5, 23 Dec" or "For a person until ..."
 * @property {boolean} passed
 * @property {{ id: string, name: string, kind: string, status: string } | null} member
 * @property {Boss | null} reports_to chosen by code (D157)
 * @property {number} price
 * @property {string} price_line
 * @property {boolean} can_test
 * @property {boolean} can_add
 * @property {boolean} can_use
 */

/**
 * An own post in the list of the Team page.
 * @typedef {object} OwnPostLine
 * @property {string} key
 * @property {string} title
 * @property {string} department
 * @property {number} version
 * @property {string} state
 * @property {string} state_label
 * @property {string} exam_line
 * @property {boolean} passed
 * @property {'ai' | 'human' | null} holder
 * @property {string | null} member_id
 * @property {string | null} holder_name
 */

/**
 * @param {string} companyId
 * @returns {Promise<OwnPostForm>}
 */
export const getOwnPostForm = (companyId) => api.get(`${base(companyId)}/form`)

/**
 * @param {string} companyId
 * @returns {Promise<{ posts: OwnPostLine[] }>}
 */
export const listOwnPosts = (companyId) => api.get(base(companyId))

/**
 * The newest version, or version N.
 * @param {string} companyId
 * @param {string} key
 * @param {number | null} [v]
 * @returns {Promise<OwnPostCard>}
 */
export const getOwnPost = (companyId, key, v = null) =>
  api.get(withQuery(one(companyId, key), { version: v ?? undefined }))

/**
 * **Save** a new own post: version 1, a draft. Nothing works yet.
 * @param {string} companyId
 * @param {OwnPostDesign} design
 * @returns {Promise<OwnPostCard>}
 */
export const createOwnPost = (companyId, design) => api.post(base(companyId), { design })

/**
 * **Save** a change: the next version, a draft. A post in use keeps working with its version.
 * @param {string} companyId
 * @param {string} key
 * @param {OwnPostDesign} design
 * @returns {Promise<OwnPostCard>}
 */
export const saveOwnPost = (companyId, key, design) => api.put(one(companyId, key), { design })

/**
 * The price shown before **Test with my examples**.
 * @param {string} companyId
 * @param {string} key
 * @param {number} v
 * @returns {Promise<{ credits: number, line: string }>}
 */
export const getExamPrice = (companyId, key, v) => api.get(`${version(companyId, key, v)}/exam-price`)

/**
 * **Test with my examples**: a task on the CEO. A second press finds the first (`is_new` false).
 * @param {string} companyId
 * @param {string} key
 * @param {number} v
 * @returns {Promise<{ task_id: string, is_new: boolean }>}
 */
export const startExam = (companyId, key, v) => api.post(`${version(companyId, key, v)}/exam`, {})

/**
 * **Add as AI (on probation)**: only a version whose examples all passed.
 * @param {string} companyId
 * @param {string} key
 * @param {number} v
 * @param {string} [name]
 * @returns {Promise<OwnPostCard>}
 */
export const addOwnPost = (companyId, key, v, name) =>
  api.post(`${version(companyId, key, v)}/add`, name ? { name } : {})

/**
 * **Use this version**: the post works with it, on probation again (D82).
 * @param {string} companyId
 * @param {string} key
 * @param {number} v
 * @returns {Promise<OwnPostCard>}
 */
export const useOwnPostVersion = (companyId, key, v) =>
  api.post(`${version(companyId, key, v)}/use`, {})
