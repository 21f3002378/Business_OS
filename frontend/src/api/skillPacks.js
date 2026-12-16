/** Skill packs for people: one click fills the skills of one kind of job. */

import { api } from './client.js'

/** @typedef {{ key: string, label: string, words: string[] }} Pack */

/**
 * @param {string} title a job title; without one every pack is listed
 * @returns {Promise<{ packs: Pack[] }>}
 */
export const listPacks = (title = '') =>
  api.get(`/skill-packs?title=${encodeURIComponent(title.trim())}`)
