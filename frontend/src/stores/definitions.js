/**
 * The company's own versions (sprint 47, S47-10): its workflows on Control → Workflows, and its
 * step lists, checklists and text plans on Control → This company. Every save is a version that
 * the server makes; the stores only keep what it answered.
 */

import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'

import * as definitions from '@/api/definitions.js'

/**
 * The values a workflow editor sends, from what the owner set and the card in use. Only the
 * settings that differ are sent; `off` and `waits` only when the workflow has such a choice.
 * @param {import('@/api/definitions.js').WorkflowCard} card
 * @param {{ settings: Record<string, number>, on: Record<string, boolean>,
 *   waits: Record<string, string[]> }} chosen
 * @returns {import('@/api/definitions.js').WorkflowValues}
 */
export function workflowValues(card, chosen) {
  /** @type {import('@/api/definitions.js').WorkflowValues} */
  const values = {}
  const settings = {}
  for (const setting of card.settings) {
    const value = chosen.settings[setting.key]
    if (Number.isInteger(value) && value !== setting.value) settings[setting.key] = value
  }
  if (Object.keys(settings).length) values.settings = settings
  if (card.switchable.length) values.off = card.switchable.filter((key) => !chosen.on[key])
  const waits = {}
  for (const [key, extra] of Object.entries(chosen.waits)) if (extra.length) waits[key] = extra
  // Sent also when empty, so a wait the owner added before can be taken away again
  if (card.steps.some((step) => step.after.length > step.fixed_after.length) || Object.keys(waits).length) {
    values.waits = Object.fromEntries(
      card.steps.map((step) => [step.key, chosen.waits[step.key] ?? []]),
    )
  }
  return values
}

/** The waits a step has on top of its file's: the owner's own. */
export const extraWaits = (step) => step.after.filter((key) => !step.fixed_after.includes(key))

export const useWorkflowsStore = defineStore('workflows', () => {
  const companyId = ref(null)
  /** @type {import('vue').ShallowRef<import('@/api/definitions.js').WorkflowCard[] | null>} */
  const cards = shallowRef(null)
  /** @type {import('vue').ShallowRef<Error | null>} */
  const error = shallowRef(null)

  /** @param {string} id */
  async function load(id) {
    if (id !== companyId.value) cards.value = null
    companyId.value = id
    error.value = null
    try {
      const found = await definitions.getWorkflows(id)
      if (id === companyId.value) cards.value = found.workflows
    } catch (e) {
      if (id === companyId.value) error.value = /** @type {Error} */ (e)
    }
  }

  /** @param {string} key */
  const cardOf = (key) => cards.value?.find((card) => card.key === key) ?? null

  /** Put one card in its place, after a save. */
  function put(card) {
    if (!cards.value) return
    cards.value = cards.value.map((each) => (each.key === card.key ? card : each))
  }

  /**
   * @param {string} key
   * @param {import('@/api/definitions.js').WorkflowValues} values
   * @param {{ signal?: AbortSignal }} [options]
   */
  const preview = (key, values, options) =>
    definitions.previewWorkflow(companyId.value, key, values, options)

  /**
   * @param {string} key
   * @param {import('@/api/definitions.js').WorkflowValues} values
   */
  async function save(key, values) {
    const saved = await definitions.saveWorkflowVersion(companyId.value, key, values)
    put(saved.workflow)
    return saved
  }

  /** After **Go back**: the card in use changed on the server. */
  const reload = () => (companyId.value ? load(companyId.value) : Promise.resolve())

  return { companyId, cards, error, load, cardOf, preview, save, reload }
})

export const useOwnListsStore = defineStore('ownLists', () => {
  const companyId = ref(null)
  /** @type {import('vue').ShallowRef<import('@/api/definitions.js').OwnList[] | null>} */
  const lists = shallowRef(null)
  /** @type {import('vue').ShallowRef<Error | null>} */
  const error = shallowRef(null)
  /** The list open in its editor. */
  /** @type {import('vue').ShallowRef<import('@/api/definitions.js').OneList | null>} */
  const open = shallowRef(null)

  /** @param {string} id */
  async function load(id) {
    if (id !== companyId.value) {
      lists.value = null
      open.value = null
    }
    companyId.value = id
    error.value = null
    try {
      const found = await definitions.getOwnLists(id)
      if (id === companyId.value) lists.value = found.lists
    } catch (e) {
      if (id === companyId.value) error.value = /** @type {Error} */ (e)
    }
  }

  /** Keep a list the server answered: open in the editor, and its line in the list. */
  function keep(one) {
    open.value = one
    const line = Object.fromEntries(
      ['kind', 'kind_label', 'key', 'title', 'version', 'state', 'as_it_came', 'yours', 'label', 'used_by'].map(
        (name) => [name, one[name]],
      ),
    )
    const same = (each) => each.kind === one.kind && each.key === one.key
    const all = lists.value ?? []
    lists.value = all.some(same) ? all.map((each) => (same(each) ? line : each)) : [...all, line]
    return one
  }

  /** @param {import('@/api/definitions.js').ListKind} kind @param {string} key */
  async function openList(kind, key) {
    open.value = null
    const id = companyId.value
    const found = await definitions.getList(id, kind, key)
    if (id === companyId.value) open.value = found
    return found
  }

  const close = () => (open.value = null)

  /** @param {import('@/api/definitions.js').ListKind} kind @param {string} key */
  const copy = async (kind, key) => keep(await definitions.copyList(companyId.value, kind, key))

  /**
   * @param {import('@/api/definitions.js').ListKind} kind
   * @param {string} key
   * @param {Record<string, any>} values
   */
  const change = async (kind, key, values) =>
    keep(await definitions.changeList(companyId.value, kind, key, values))

  /** @param {string} title @param {Record<string, any>} [values] */
  const newPlan = async (title, values) =>
    keep(await definitions.newTextPlan(companyId.value, title, values))

  /** After **Go back**: the version in use changed on the server. */
  async function reloadOpen() {
    const one = open.value
    if (!one) return
    keep(await definitions.getList(companyId.value, one.kind, one.key))
  }

  return { companyId, lists, error, open, load, openList, close, copy, change, newPlan, reloadOpen }
})
