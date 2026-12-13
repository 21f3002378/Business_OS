/** Whether the company on screen can hire, and for which work. */

import { defineStore } from 'pinia'

import { getHiring } from '@/api/hiring.js'
import { remoteRecord } from '@/lib/remote.js'

export const useHiringStore = defineStore('hiring', () => remoteRecord(getHiring))
