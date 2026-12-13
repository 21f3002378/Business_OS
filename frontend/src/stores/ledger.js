/** The company's money: the totals and the entries behind them. */

import { defineStore } from 'pinia'

import { getLedgerSummary, listLedgerEntries, listOpenBills } from '@/api/ledger.js'
import { remoteList, remoteRecord } from '@/lib/remote.js'

export const useLedgerSummaryStore = defineStore('ledgerSummary', () =>
  remoteRecord(getLedgerSummary),
)

export const useLedgerEntriesStore = defineStore('ledgerEntries', () =>
  remoteList(listLedgerEntries),
)

export const useOpenBillsStore = defineStore('openBills', () => remoteRecord(listOpenBills))
