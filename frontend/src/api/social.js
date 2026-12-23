/**
 * The Posts page of the social media team (S46-11, D292): settings, what Zoya may use, the
 * month's plan and **Use this plan**. Owner only; a staff login and a company without the
 * `social` pack get 404. The app posts nothing (D103): the owner does.
 */

import { api, withQuery } from './client.js'

/**
 * @typedef {object} SocialSettings
 * @property {Record<string, number>} platforms {platform key: posts a month}
 * @property {string} goal a key of `choices.goals`
 * @property {string | null} goal_item_id the product of "Sell more of a product"
 * @property {string[]} tags the owner's hashtags, each with its "#"
 * @property {string} contact_line
 */

/**
 * @typedef {object} PlatformChoice
 * @property {string} key
 * @property {string} name in the user's language
 * @property {{ key: string, label: string }[]} formats
 * @property {string[]} usual_days for example ["tue", "thu", "sat"]
 * @property {string} usual_time for example "19:00"
 */

/**
 * @typedef {object} SocialChoices
 * @property {PlatformChoice[]} platforms
 * @property {{ key: string, label: string }[]} goals
 * @property {{ fewest: number, most: number }} per_month
 * @property {number} most_tags
 * @property {number} most_contact_chars
 * @property {number} most_about_chars
 * @property {Record<string, string>} post_states {state: its words}
 */

/**
 * One thing that may be posted, as code wrote it. Never a client's name, contact or amount.
 * @typedef {object} Material
 * @property {'order' | 'clip' | 'item'} type
 * @property {string} id
 * @property {'video' | 'clip' | 'photo'} kind
 * @property {string} title
 * @property {string} line code's line, as Zoya reads it
 * @property {string | null} shape for example "16:9"
 * @property {number | null} seconds
 * @property {string | null} finished_on
 * @property {string[]} file_ids the final file, the clip or the product's photos
 * @property {boolean} has_link delivered as a link, not as a file in the app
 * @property {boolean} can_give_clips
 * @property {boolean} client_work a client's work: off until the owner allows it
 * @property {boolean} may_post
 * @property {string[]} posted_on platform keys
 * @property {string} about a clip's hook or "About this product"
 * @property {number | null} sold pieces sold lately (products)
 * @property {string | null} from_id the order a clip was cut from
 */

/**
 * @typedef {object} SocialPost
 * @property {string} id
 * @property {string} plan_id
 * @property {string} platform
 * @property {string} platform_name
 * @property {string} format
 * @property {string} format_label
 * @property {string} day "2027-01-12"; code's, never the model's
 * @property {string} at "19:00", shown only
 * @property {string} state proposed, skipped, planned, waiting_for_clip, written, ready,
 *   posted or outdated
 * @property {string} state_label
 * @property {boolean} new_clip a new short clip is asked of the video team
 * @property {string | null} clip_file_id
 * @property {{ kind: string, title: string, line: string, about: string, shape: string | null,
 *   seconds: number | null, source: { type: string, id: string, file_ids: string[],
 *   link: string | null } }} material
 * @property {string[]} because the goal and fact texts cited
 * @property {Record<string, string>} texts {label: text}
 * @property {boolean} texts_plain code's plain text
 * @property {boolean} show_price
 * @property {string | null} posted_at
 * @property {string | null} posted_link
 */

/**
 * @typedef {object} SocialPlan
 * @property {string} id
 * @property {string} month the first day of the month planned
 * @property {'proposed' | 'accepted' | 'outdated'} state
 * @property {string} state_label
 * @property {boolean} by_code code planned: the model's answer had no valid pick
 * @property {string[]} goals
 * @property {string[]} facts the lines of what worked that the plan read
 * @property {string[]} problems
 * @property {string | null} decided_at
 * @property {string | null} created_at
 * @property {SocialPost[]} posts by day
 */

/**
 * @typedef {object} MonthPlans
 * @property {string} month "2027-01"
 * @property {SocialPlan[]} plans newest first
 * @property {boolean} planning Zoya is planning now
 * @property {string | null} task_id
 */

/** @param {string} companyId */
const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/social`

/**
 * @param {string} companyId
 * @returns {Promise<{ settings: SocialSettings | null, choices: SocialChoices }>}
 */
export const getSettings = (companyId) => api.get(`${base(companyId)}/settings`)

/**
 * **Save**. A wrong value answers 422 with `fields`.
 * @param {string} companyId
 * @param {SocialSettings} values
 * @returns {Promise<{ settings: SocialSettings, choices: SocialChoices }>}
 */
export const saveSettings = (companyId, values) => api.put(`${base(companyId)}/settings`, values)

/**
 * @param {string} companyId
 * @returns {Promise<{ work: Material[], clips: Material[], products: Material[] }>}
 */
export const getMaterial = (companyId) => api.get(`${base(companyId)}/material`)

/**
 * **May be posted**: the owner's word for one finished work.
 * @param {string} companyId
 * @param {string} enquiryId
 * @param {boolean} value
 * @returns {Promise<{ enquiry_id: string, value: boolean }>}
 */
export const setMayPost = (companyId, enquiryId, value) =>
  api.post(`${base(companyId)}/material/orders/${encodeURIComponent(enquiryId)}/may-post`, {
    value,
  })

/**
 * "About this product": one short line the posts may use.
 * @param {string} companyId
 * @param {string} itemId
 * @param {string} text
 * @returns {Promise<{ item_id: string, about: string }>}
 */
export const setAbout = (companyId, itemId, text) =>
  api.put(`${base(companyId)}/material/items/${encodeURIComponent(itemId)}/about`, { text })

/**
 * **Plan the month**: Zoya plans at once, once a day. 409 `no_settings` or `no_social_team`.
 * @param {string} companyId
 * @param {string} [month] "YYYY-MM"; the rest of this month when left out
 * @returns {Promise<{ task_id: string, started: boolean }>}
 */
export const startPlan = (companyId, month) =>
  api.post(`${base(companyId)}/plans/start`, month ? { month } : {})

/**
 * @param {string} companyId
 * @param {string} [month] "YYYY-MM"; this month when left out
 * @returns {Promise<MonthPlans>}
 */
export const getPlans = (companyId, month) =>
  api.get(withQuery(`${base(companyId)}/plans`, { month }))

/**
 * **Use this plan**: the ticked posts are planned, the others skipped. A plan answered already
 * answers 409.
 * @param {string} companyId
 * @param {string} planId
 * @param {string[]} postIds
 * @returns {Promise<SocialPlan>}
 */
export const acceptPlan = (companyId, planId, postIds) =>
  api.post(`${base(companyId)}/plans/${encodeURIComponent(planId)}/accept`, { post_ids: postIds })

// The second pass (S46-08 to S46-10) adds here, once their routes exist: the week's pack,
// Write again, I posted it, Not this one, Download all, and the exports with "What worked".
