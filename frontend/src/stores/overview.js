/** The key numbers, the numbers that fit the business, and the report of a period. */

import { defineStore } from 'pinia'

import { getInsights, getOverview, getReport } from '@/api/overview.js'
import { remoteRecord } from '@/lib/remote.js'

export const useOverviewStore = defineStore('overview', () => remoteRecord(getOverview))

export const useInsightsStore = defineStore('insights', () => remoteRecord(getInsights))
export const useReportStore = defineStore('report', () => remoteRecord(getReport))
