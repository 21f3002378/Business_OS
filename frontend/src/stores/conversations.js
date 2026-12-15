/** The conversation that is open in the office, and the list of those of a room. */

import { defineStore } from 'pinia'

import { getConversation, listConversations } from '@/api/conversations.js'
import { remoteList, remoteRecord } from '@/lib/remote.js'

export const useConversationStore = defineStore('conversation', () => remoteRecord(getConversation))
export const useConversationListStore = defineStore('conversationList', () =>
  remoteList(listConversations),
)
