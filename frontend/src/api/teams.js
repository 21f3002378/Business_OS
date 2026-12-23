/** The teams of the catalog, where each stands in this company, and setting one up (S45-01, S45-07). */

import { api } from './client.js'

/**
 * @typedef {object} TeamPost
 * @property {string} key
 * @property {string} title
 * @property {boolean} required the team does nothing without it
 * @property {boolean} offered false: this business cannot have the post
 * @property {boolean} held
 * @property {'ai' | 'human' | null} holder
 * @property {string | null} holder_name
 * @property {boolean} person_only
 * @property {boolean} offered_as_ai false until its exam is passed
 * @property {string[]} tested the exam of each work, in words
 * @property {number} credits_a_month
 */

/**
 * @typedef {object} TeamWorkflow
 * @property {string} key
 * @property {string} title
 * @property {boolean} installed
 * @property {boolean} enabled
 * @property {string[]} missing_for the post keys it waits for
 * @property {{ post: string, team: string | null }[]} comes_from posts of another team; team null: the CEO
 */

/**
 * @typedef {object} TeamRule
 * @property {string} key
 * @property {boolean} present
 * @property {boolean} enabled
 * @property {boolean} off_by_owner the owner switched it off before
 * @property {string | null} label
 */

/**
 * @typedef {object} Team
 * @property {string} key
 * @property {number} version
 * @property {string} title
 * @property {string} about
 * @property {string} department the fixed department key (D60)
 * @property {boolean} department_there its room exists
 * @property {boolean} set_up every required post is held
 * @property {boolean} needs_met
 * @property {string | null} missing_need the first reason it cannot be set up
 * @property {number} credits_a_month about, worked out by code
 * @property {TeamPost[]} posts
 * @property {TeamWorkflow[]} workflows
 * @property {TeamRule[]} rules
 * @property {{ kind: string, key: string, met: boolean, reason: string | null }[]} needs
 */

/**
 * HR's team card, made by code (S45-07): the posts to tick, what will run, the needs, the credits.
 * @typedef {object} TeamCard
 * @property {string} group_id the id of this card's "Add these": the same id twice sets up once
 * @property {{ key: string, version: number, title: string, about: string, department: string, department_there: boolean }} team
 * @property {boolean} set_up
 * @property {{ key: string, title: string, name: string, kind: 'ai' | 'person', person_only: boolean, offered_as_ai: boolean, tested: string[], credits_a_month: number, does: string, required: boolean, ticked: boolean }[]} rows
 *   the posts nobody holds yet
 * @property {{ key: string, title: string, holder: string | null, holder_name: string | null }[]} held
 * @property {{ key: string, title: string, installed: boolean, enabled: boolean, says: string }[]} workflows
 * @property {{ key: string, label: string | null, present: boolean, enabled: boolean, off_by_owner: boolean, says: string }[]} rules
 * @property {{ kind: string, key: string, met: boolean, reason: string | null }[]} needs
 * @property {boolean} needs_met false: no "Add these"; missing_need says why
 * @property {string | null} missing_need
 * @property {number} credits_a_month about, worked out by code
 * @property {string | null} by Pooja's name when an AI employee holds HR
 */

/**
 * @typedef {object} SetUpRow
 * @property {string} key the post
 * @property {'ai' | 'person'} kind
 * @property {string} name empty: the post's own name
 */

/**
 * @typedef {object} SetUp
 * @property {string} team
 * @property {string} group_id
 * @property {string[]} member_ids
 * @property {string[]} posts the post keys added
 * @property {string[]} workflows installed now
 * @property {string[]} rules switched on again
 * @property {boolean} again the same press as before: nothing new was done
 * @property {string | null} first_week_by who writes the first-week list; null: code's list, kept at once
 */

/**
 * @typedef {object} FirstWeek
 * @property {string} team
 * @property {'none' | 'writing' | 'written'} state
 * @property {string | null} text
 * @property {boolean | null} plain true: code's plain list
 * @property {string | null} says what to show while it is written
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/teams`

/**
 * @param {string} companyId
 * @returns {Promise<{ teams: Team[] }>}
 */
export const listTeams = (companyId) => api.get(base(companyId))

/**
 * @param {string} companyId
 * @param {string} key the team
 * @returns {Promise<TeamCard>}
 */
export const teamCard = (companyId, key) =>
  api.get(`${base(companyId)}/${encodeURIComponent(key)}/card`)

/**
 * "Add these": the ticked posts of a team, its workflows and rules, all or nothing. The same
 * `group_id` twice sets it up once.
 * @param {string} companyId
 * @param {string} key the team
 * @param {{ group_id: string, rows: SetUpRow[], proposal_id?: string }} body
 * @returns {Promise<SetUp>}
 */
export const setUpTeam = (companyId, key, body) =>
  api.post(`${base(companyId)}/${encodeURIComponent(key)}/set-up`, body)

/**
 * The newest first-week list of a team, or that it is still being written.
 * @param {string} companyId
 * @param {string} key
 * @returns {Promise<FirstWeek>}
 */
export const firstWeekOf = (companyId, key) =>
  api.get(`${base(companyId)}/${encodeURIComponent(key)}/first-week`)
