/** The files of a company, for its owner. */

import { api } from '@/api/client.js'

const base = (companyId) => `/companies/${encodeURIComponent(companyId)}/files`
const one = (companyId, fileId) => `${base(companyId)}/${encodeURIComponent(fileId)}`

export const getFiles = (companyId) => api.get(base(companyId))
export const addFile = (companyId, name, contentBase64) =>
  api.post(base(companyId), { name, content_base64: contentBase64 })
export const changeFile = (companyId, fileId, body) => api.patch(one(companyId, fileId), body)
export const deleteFile = (companyId, fileId) => api.delete(one(companyId, fileId))
export const downloadUrl = (companyId, fileId) => `/api/v1${one(companyId, fileId)}/download`
