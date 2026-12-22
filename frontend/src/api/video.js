/** The doubts of a video order: the questions, the message to the client, the answers. */

import { api } from '@/api/client.js'

/**
 * @typedef {object} Doubt
 * @property {string} id
 * @property {string} key
 * @property {'code' | 'editor'} source
 * @property {string} question
 * @property {{ key: string, label: string }[]} choices
 * @property {string} default
 * @property {'found' | 'asked' | 'answered'} state
 * @property {string | null} answer
 * @property {string | null} proposed
 * @property {boolean} defaulted
 * @property {string} words
 */

/**
 * @typedef {object} DoubtMessage
 * @property {string} id
 * @property {string} text
 * @property {string | null} sent_on
 * @property {string | null} answer_text
 */

/** @typedef {{ doubts: Doubt[], ask: DoubtMessage | null, note: DoubtMessage | null, answer_within_hours: number }} DoubtsPanel */

const base = (companyId, orderId) =>
  `/companies/${encodeURIComponent(companyId)}/video/orders/${encodeURIComponent(orderId)}/doubts`

/** @returns {Promise<DoubtsPanel>} */
export const getDoubts = (companyId, orderId) => api.get(base(companyId, orderId))

/** @returns {Promise<DoubtsPanel>} */
export const doubtsSent = (companyId, orderId) => api.post(`${base(companyId, orderId)}/sent`)

/** @returns {Promise<DoubtsPanel>} */
export const pasteDoubtsAnswer = (companyId, orderId, text) =>
  api.post(`${base(companyId, orderId)}/answer`, { text })

/**
 * @param {Record<string, string>} [chosen] the owner's own choice for a doubt: {doubt id: key}
 * @returns {Promise<DoubtsPanel>}
 */
export const useDoubtAnswers = (companyId, orderId, chosen = {}) =>
  api.post(`${base(companyId, orderId)}/use`, { chosen })

/** @returns {Promise<DoubtsPanel>} */
export const doubtsNoteSent = (companyId, orderId) =>
  api.post(`${base(companyId, orderId)}/note-sent`)

/**
 * @typedef {object} CutSection
 * @property {string} title
 * @property {number | null} [start] seconds in the made video
 * @property {number | null} [end]
 */

/**
 * @typedef {object} CutMoment
 * @property {number} number
 * @property {string} title
 * @property {string} hook
 * @property {number | null} start seconds in the talk
 * @property {number | null} end
 * @property {number} seconds
 * @property {string} first_words
 */

/**
 * @typedef {object} CutClip
 * @property {number} number
 * @property {string} title
 * @property {number} seconds
 * @property {string} state
 * @property {CutCheck[]} checks
 * @property {string | null} file_id the clip's own file, after the final render
 */

/**
 * @typedef {object} CutCheck
 * @property {string} key
 * @property {boolean} ok
 * @property {string} reason
 */

/**
 * @typedef {object} Cut
 * @property {string} id
 * @property {number} round
 * @property {'planned' | 'approved' | 'cut' | 'rendered' | 'checked' | 'final'} state
 * @property {string | null} plan_text Ishaan's plan in plain sentences
 * @property {string | null} change what the owner asked to change, if anything
 * @property {CutSection[]} sections
 * @property {CutMoment[]} moments the short clips of the plan (empty for other cuts)
 * @property {CutClip[]} clips the clips made from them
 * @property {{ file_id: string, text: string, by_model: boolean, notes: string[], checks: CutCheck[] } | null} thumbnail
 * @property {number | null} total seconds of the made video
 * @property {CutCheck[]} checks
 * @property {{ title: string, description: string, thumbnails: string[], chapters: CutSection[] } | null} titles
 * @property {string | null} preview_file_id
 * @property {string | null} final_file_id
 * @property {{ key: string, label: string }[]} downloads
 * @property {boolean} may_make_final
 * @property {boolean} final_pressed
 * @property {Talk | null} [talk] a talk of several people: who speaks, cameras, notes, clips
 * @property {Told | null} [told] a video told by a narrated voice: the lines, the voice, the pictures
 */

/**
 * @typedef {object} Talk
 * @property {string} how how the speakers were found
 * @property {{ key: string, name: string, share: number }[]} speakers
 * @property {number} overlap_seconds
 * @property {boolean} may_swap names can change while the plan waits
 * @property {{ file_id: string, who: string, in_step: boolean, starts_at: number | null }[]} cameras
 * @property {{ summary: string, points: string[] } | null} notes
 * @property {boolean} sound_only
 * @property {string | null} clip_order_id
 */

const cutBase = (companyId, orderId) =>
  `/companies/${encodeURIComponent(companyId)}/video/orders/${encodeURIComponent(orderId)}/cut`

/** @returns {Promise<{ cut: Cut | null }>} */
export const getCut = (companyId, orderId) => api.get(cutBase(companyId, orderId))

/** The owner presses Approve: the cut may be made. */
export const approveCut = (companyId, orderId) => api.post(`${cutBase(companyId, orderId)}/approve`)

/** One sentence: Ishaan plans again. It approves nothing. */
export const changeCut = (companyId, orderId, text) =>
  api.post(`${cutBase(companyId, orderId)}/change`, { text })

/** Say who is who in a talk, while the plan waits. It approves nothing. */
export const nameSpeakers = (companyId, orderId, names) =>
  api.put(`${cutBase(companyId, orderId)}/speakers`, { names })

/** "Make the final file". */
export const makeFinal = (companyId, orderId) => api.post(`${cutBase(companyId, orderId)}/final`)

/** The address of a download of the cut: subtitles, timeline files. */
export const cutDownloadUrl = (companyId, orderId, kind) =>
  `/api/v1${cutBase(companyId, orderId)}/download/${encodeURIComponent(kind)}`

/** The owner edits one line of the script while it waits. It approves nothing. */
export const editScriptLine = (companyId, orderId, lineId, text) =>
  api.put(`${cutBase(companyId, orderId)}/lines/${encodeURIComponent(lineId)}`, { text })

/** The owner picks the voice while the script waits: a valid consent id, or null for a standard voice. */
export const chooseVoice = (companyId, orderId, consentId) =>
  api.put(`${cutBase(companyId, orderId)}/voice`, { consent_id: consentId })

/** The address of the small picture of one shot. */
export const shotPictureUrl = (companyId, orderId, shotId) =>
  `/api/v1${cutBase(companyId, orderId)}/shot/${encodeURIComponent(shotId)}`

/**
 * @typedef {object} Told A video told by a narrated voice
 * @property {'copy' | 'standard' | 'recorded' | null} mode
 * @property {string} language
 * @property {boolean} may_edit the script still waits for Approve
 * @property {string | null} chosen the consent of the copy
 * @property {{ consent_id: string | null, label: string }[]} options
 * @property {string | null} narration_file_id
 * @property {string | null} engine
 * @property {boolean} picked_by_model
 * @property {{ id: string, text: string, seconds: number, start: number | null, end: number | null, shots: { id: string, kind: string }[] }[]} lines
 */
