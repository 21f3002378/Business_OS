/** The company's stock: its items, and the movements of the item that is open. */

import { defineStore } from 'pinia'

import { listItems, listMovements } from '@/api/inventory.js'
import { remoteList } from '@/lib/remote.js'

export const useItemsStore = defineStore('items', () => remoteList(listItems))

export const useMovementsStore = defineStore('movements', () => remoteList(listMovements))
