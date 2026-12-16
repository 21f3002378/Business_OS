/**
 * Who is logged in, which companies they belong to, and which one they are looking at.
 */

import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import * as authApi from '@/api/auth.js'
import { ApiError } from '@/api/client.js'

/** The company the owner last looked at, so a reload opens the same one. */
export const COMPANY_STORAGE_KEY = 'businessos.companyId'

/** @returns {string | null} */
function readStoredCompanyId() {
  try {
    return localStorage.getItem(COMPANY_STORAGE_KEY)
  } catch {
    return null // storage can be blocked by the browser
  }
}

/** @param {string | null} companyId */
function writeStoredCompanyId(companyId) {
  try {
    if (companyId) localStorage.setItem(COMPANY_STORAGE_KEY, companyId)
    else localStorage.removeItem(COMPANY_STORAGE_KEY)
  } catch {
    // storage can be blocked by the browser; the choice then lasts until reload
  }
}

export const useSessionStore = defineStore('session', () => {
  /** @type {import('vue').Ref<import('@/api/auth.js').User | null>} */
  const user = ref(null)
  /** @type {import('vue').Ref<import('@/api/auth.js').Membership[]>} */
  const memberships = ref([])
  /** The companies that were put away. @type {import('vue').Ref<import('@/api/auth.js').Membership[]>} */
  const archived = ref([])
  /** Companies that were described and not created yet. @type {import('vue').Ref<import('@/api/auth.js').Draft[]>} */
  const drafts = ref([])
  /** @type {import('vue').Ref<string | null>} */
  const selectedCompanyId = ref(readStoredCompanyId())
  /** True once the server has said whether someone is logged in. */
  const loaded = ref(false)
  /** Has the role of the control room (the server still asks for a code). */
  const isAdmin = ref(false)
  /** A notice from the admin for everybody. */
  const notice = ref('')

  const isLoggedIn = computed(() => user.value !== null)
  /** The company on screen: the chosen one, else the first; null when there is none. */
  const currentMembership = computed(
    () =>
      memberships.value.find((m) => m.company_id === selectedCompanyId.value) ??
      memberships.value[0] ??
      null,
  )
  const currentCompanyId = computed(() => currentMembership.value?.company_id ?? null)

  /** Some pages and buttons are for the owner only; the API refuses others anyway. */
  const isOwner = computed(() => currentMembership.value?.role === 'owner')
  /** Nothing of a real company goes to the voice services of the browser. */
  const isSample = computed(() => currentMembership.value?.is_sample === true)
  /** Speaking and listening: always in a sample company, in a real one after the owner agreed. */
  const speechAllowed = computed(
    () => isSample.value || currentMembership.value?.speech_agreed === true,
  )

  /**
   * Whether the user may open a page with the company on screen.
   * @param {import('vue-router').RouteMeta} meta
   */
  function mayOpen(meta) {
    return (!meta.needsPack || hasPack(meta.needsPack)) && (!meta.needsOwner || isOwner.value)
  }

  /**
   * Whether the company on screen uses a feature, for example "inventory".
   * @param {string} pack
   */
  function hasPack(pack) {
    return currentMembership.value?.packs.includes(pack) ?? false
  }

  /** @param {import('@/api/auth.js').Me | null} me */
  function apply(me) {
    user.value = me?.user ?? null
    isAdmin.value = me?.is_admin ?? false
    notice.value = me?.notice ?? ''
    const all = me?.memberships ?? []
    memberships.value = all.filter((m) => !m.archived)
    archived.value = all.filter((m) => m.archived)
    drafts.value = me?.drafts ?? []
    loaded.value = true
  }

  /**
   * Ask the server who is logged in. A 401 only means nobody is.
   * @throws {ApiError} when the server cannot answer
   */
  async function load() {
    try {
      apply(await authApi.getMe())
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        apply(null)
        return
      }
      throw error
    }
  }

  /** @type {Promise<void> | null} */
  let pending = null
  /** Load once; navigations that start while loading share the same request. */
  function ensureLoaded() {
    if (loaded.value) return Promise.resolve()
    pending ??= load().finally(() => {
      pending = null
    })
    return pending
  }

  /**
   * @param {string} email
   * @param {string} password
   */
  async function login(email, password) {
    await authApi.login(email, password)
    await load()
  }

  async function logout() {
    try {
      await authApi.logout()
    } catch (error) {
      // A 401 means the server session had already ended: nothing left to end.
      if (!(error instanceof ApiError && error.status === 401)) throw error
    }
    forget()
    selectCompany(null)
  }

  /** @param {'en' | 'hi'} language */
  async function chooseLanguage(language) {
    const saved = await authApi.setLanguage(language)
    if (user.value) user.value = { ...user.value, language: saved.language }
  }

  /** Drop what we know about the user, for example after their session ended. */
  function forget() {
    apply(null)
  }

  /** @param {string | null} companyId */
  function selectCompany(companyId) {
    selectedCompanyId.value = companyId
    writeStoredCompanyId(companyId)
  }

  /**
   * Show a company the user just created and switch to it.
   * @param {import('@/api/companies.js').Company} company
   */
  function addCompany(company) {
    forgetDraft(company.id)
    memberships.value = [
      // "Create" from a description gives the same company again after a second click
      ...memberships.value.filter((m) => m.company_id !== company.id),
      {
        company_id: company.id,
        company_name: company.name,
        role: company.role,
        is_sample: company.is_sample,
        packs: company.packs,
        archived: false,
      },
    ]
    selectCompany(company.id)
  }

  /** @param {import('@/api/builder.js').Plan} plan */
  function addDraft(plan) {
    forgetDraft(plan.company_id)
    const { company_id, description, is_sample } = plan
    const started_at = new Date().toISOString()
    drafts.value = [{ company_id, description, is_sample, started_at }, ...drafts.value]
  }

  /** It was created or thrown away. @param {string} companyId */
  function forgetDraft(companyId) {
    drafts.value = drafts.value.filter((draft) => draft.company_id !== companyId)
  }

  return {
    user,
    memberships,
    archived,
    drafts,
    selectedCompanyId,
    loaded,
    isLoggedIn,
    currentMembership,
    currentCompanyId,
    isOwner,
    isSample,
    speechAllowed,
    hasPack,
    isAdmin,
    notice,
    mayOpen,
    load,
    ensureLoaded,
    login,
    logout,
    chooseLanguage,
    forget,
    selectCompany,
    addCompany,
    addDraft,
    forgetDraft,
  }
})
