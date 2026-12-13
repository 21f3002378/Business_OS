/** What the owner decided, and the rules for what employees may do. */

import { defineStore } from 'pinia'

import { getRules, listDecisions } from '@/api/control.js'
import { remoteList, remoteRecord } from '@/lib/remote.js'

export const useDecisionsStore = defineStore('decisions', () => remoteList(listDecisions))
export const useRulesStore = defineStore('rules', () => remoteRecord(getRules))
