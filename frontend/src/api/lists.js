/** Lists the owner asked for and approved. */

import { api, withQuery } from '@/api/client.js'

const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/lists`
const one = (companyId, listId) => `${base(companyId)}/${encodeURIComponent(listId)}`
const row = (companyId, listId, rowId) =>
  `${one(companyId, listId)}/rows/${encodeURIComponent(rowId)}`

/** Customers and sellers, to choose one in a line of a list. */
export const getContactChoices = (companyId) =>
  api.get(
    withQuery(`/companies/${encodeURIComponent(companyId)}/contacts`, {
      status: 'active',
      limit: 100,
    }),
  )

export const getLists = (companyId) => api.get(base(companyId))
export const getReminders = (companyId) => api.get(`${base(companyId)}/reminders`)
export const askForList = (companyId, words, listId = null) =>
  api.post(`${base(companyId)}/ask`, listId ? { words, list_id: listId } : { words })
export const getList = (companyId, listId) => api.get(one(companyId, listId))
export const archiveList = (companyId, listId) => api.post(`${one(companyId, listId)}/archive`)
export const addRow = (companyId, listId, data) => api.post(`${one(companyId, listId)}/rows`, { data })
export const changeRow = (companyId, listId, rowId, data) =>
  api.patch(row(companyId, listId, rowId), { data })
export const archiveRow = (companyId, listId, rowId) =>
  api.post(`${row(companyId, listId, rowId)}/archive`)
