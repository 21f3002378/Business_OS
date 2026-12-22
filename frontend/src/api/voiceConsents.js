/** A speaker's consent to a copy of their voice, for one client's videos (sprint 43, D188). */

import { api } from '@/api/client.js'

/**
 * @typedef {object} VoiceConsent
 * @property {string} id
 * @property {string} speaker_name
 * @property {'en' | 'hi'} language
 * @property {string} text
 * @property {'recorded' | 'valid' | 'withdrawn'} state
 * @property {number | null} words_heard
 * @property {string} created_at
 * @property {string | null} checked_at
 * @property {string | null} withdrawn_at
 * @property {string | null} withdrawn_why
 * @property {boolean} has_recording
 */

const base = (companyId, contactId) =>
  `/companies/${encodeURIComponent(companyId)}/video/contacts/${encodeURIComponent(contactId)}/voice-consents`

/** @returns {Promise<{ consents: VoiceConsent[], page: Record<string, string> }>} */
export const listConsents = (companyId, contactId) => api.get(base(companyId, contactId))

/** The sentence to read, and where the recording goes. */
export const startConsent = (companyId, contactId, speakerName, language) =>
  api.post(`${base(companyId, contactId)}/start`, { speaker_name: speakerName, language })

export const recordedConsent = (companyId, contactId, fileId, speakerName, language) =>
  api.post(`${base(companyId, contactId)}/recorded`, {
    file_id: fileId,
    speaker_name: speakerName,
    language,
  })

/** The owner listened and says so. */
export const checkConsent = (companyId, contactId, consentId) =>
  api.post(`${base(companyId, contactId)}/${encodeURIComponent(consentId)}/check`)

export const withdrawConsent = (companyId, contactId, consentId, why) =>
  api.post(`${base(companyId, contactId)}/${encodeURIComponent(consentId)}/withdraw`, { why })

export const recordingUrl = (companyId, contactId, consentId) =>
  `/api/v1${base(companyId, contactId)}/${encodeURIComponent(consentId)}/recording`
