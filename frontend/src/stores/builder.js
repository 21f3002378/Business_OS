/** The company that is being described now. */

import { defineStore } from 'pinia'

import { getPlan } from '@/api/builder.js'
import { remoteRecord } from '@/lib/remote.js'

export const usePlanStore = defineStore('plan', () => remoteRecord(getPlan))
