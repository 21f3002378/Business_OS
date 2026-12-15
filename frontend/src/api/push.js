/** The notice on the phone. */

import { api } from './client.js'

/**
 * @typedef {object} PushState
 * @property {boolean} available the server has its keys
 * @property {string | null} public_key
 * @property {boolean} on this login has switched it on
 */

/** @returns {Promise<PushState>} */
export const getPush = () => api.get('/push')

/** @param {PushSubscriptionJSON} subscription @returns {Promise<PushState>} */
export const switchOn = (subscription) => api.post('/push/on', subscription)

/** @param {string | null} [endpoint] @returns {Promise<PushState>} */
export const switchOff = (endpoint = null) => api.post('/push/off', { endpoint })
