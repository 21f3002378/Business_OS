/** The key numbers on the home screen. */

import { defineStore } from 'pinia'

import { getOverview } from '@/api/overview.js'
import { remoteRecord } from '@/lib/remote.js'

export const useOverviewStore = defineStore('overview', () => remoteRecord(getOverview))
