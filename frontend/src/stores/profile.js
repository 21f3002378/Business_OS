/** The job of the employee whose profile is open. */

import { defineStore } from 'pinia'

import { getProfile } from '@/api/members.js'
import { remoteRecord } from '@/lib/remote.js'

export const useProfileStore = defineStore('profile', () => remoteRecord(getProfile))
