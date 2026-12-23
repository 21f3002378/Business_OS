/**
 * Your own post (sprint 47, S47-09, D305, D306): what the form offers, the company's own posts,
 * and the one post that is open. Every save is a version the server makes and checks; the store
 * only keeps what it answered.
 *
 * The form works on a **draft**: the design with a small id on each work, sort and example, so
 * that an example's right answer stays with its work and its sort while the owner renames or
 * reorders them. `draftFromDesign` and `designOf` turn one into the other.
 */

import { defineStore } from 'pinia'
import { ref, shallowRef } from 'vue'

import * as ownPosts from '@/api/ownPosts.js'
import { markPerson as markPersonOf } from '@/api/posts.js'

export const SORT = 'ab.sort'
export const WRITE = 'ab.write'
export const FILL = 'ab.fill_form'
export const CHECK = 'ab.check'
export const ANSWER = 'ab.answer'

/** The examples a test needs, and the most a post may have (also in the server's bounds). */
export const NEEDED = 5
export const MOST_EXAMPLES = 10

let counter = 0
/** A small id for the page only; never sent. */
export const newUid = () => `u${++counter}`

/**
 * @typedef {{ uid: string, key?: string, label: string, means: string, to_owner: boolean }} DraftSort
 * @typedef {{ uid: string, ability: string, title: string, settings: Record<string, any> }} DraftWork
 * @typedef {{ uid: string, text: string, right: Record<string, Record<string, any>> }} DraftExample
 * @typedef {object} Draft
 * @property {string} title
 * @property {string} does
 * @property {string} department
 * @property {DraftWork[]} works
 * @property {boolean} then a written reply after the sort
 * @property {string[]} lines
 * @property {string[]} never
 * @property {string | null} schedule
 * @property {number} credits_a_month
 * @property {DraftExample[]} examples
 */

const emptySort = () => ({ uid: newUid(), label: '', means: '', to_owner: false })

/**
 * The settings a new work starts with: filled, so a beginner can go on (the board's risk).
 * @param {string} ability
 * @param {import('@/api/ownPosts.js').OwnPostForm | null} form
 */
export function startSettings(ability, form) {
  if (ability === SORT) return { sorts: [emptySort(), emptySort()] }
  if (ability === WRITE) return { plan: form?.plans?.[0]?.key ?? '' }
  if (ability === FILL) return { form: form?.forms?.[0]?.key ?? '' }
  if (ability === CHECK) return { checklist: form?.checklists?.[0]?.key ?? '' }
  return { longest: 80 }
}

/** The right answer of an example for one work, empty. */
export function emptyRight(ability) {
  if (ability === SORT) return { sort: '' }
  if (ability === FILL) return { values: [], missing: [] }
  if (ability === CHECK) return { points: {} }
  if (ability === ANSWER) return { must_say: [], never_say: [], not_known: false }
  return { must_say: [], never_say: [] }
}

/**
 * @param {string} ability
 * @param {import('@/api/ownPosts.js').OwnPostForm | null} form
 * @returns {DraftWork}
 */
export function newWork(ability, form) {
  const label = form?.abilities?.find((each) => each.key === ability)?.label ?? ''
  return { uid: newUid(), ability, title: label, settings: startSettings(ability, form) }
}

export const newExample = () => ({ uid: newUid(), text: '', right: {} })

/** @returns {Draft} */
export function emptyDraft() {
  return {
    title: '',
    does: '',
    department: '',
    works: [],
    then: false,
    lines: [],
    never: [],
    schedule: null,
    credits_a_month: 0,
    examples: Array.from({ length: NEEDED }, newExample),
  }
}

/**
 * The work a written reply follows, and the reply: the first sort and the first write after it.
 * @param {{ ability: string }[]} works
 * @returns {{ from: number, to: number } | null}
 */
export function thenPair(works) {
  const from = works.findIndex((work) => work.ability === SORT)
  if (from < 0) return null
  const to = works.findIndex((work, index) => index > from && work.ability === WRITE)
  return to < 0 ? null : { from, to }
}

/** The right answer of one example for one work, made sure to be there. */
export function rightOf(example, work) {
  if (!example.right[work.uid]) example.right[work.uid] = emptyRight(work.ability)
  return example.right[work.uid]
}

/**
 * A design the server sent, as the form's draft.
 * @param {import('@/api/ownPosts.js').OwnPostDesign} design
 * @returns {Draft}
 */
export function draftFromDesign(design) {
  const works = design.works.map((work) => {
    const settings = structuredClone(work.settings ?? {})
    if (work.ability === SORT) {
      settings.sorts = (settings.sorts ?? []).map((sort) => ({
        uid: newUid(),
        key: sort.key,
        label: sort.label ?? '',
        means: sort.means ?? '',
        to_owner: Boolean(sort.to_owner),
      }))
    }
    return { uid: newUid(), ability: work.ability, title: work.title, settings }
  })
  const examples = (design.examples ?? []).map((example) => {
    /** @type {Record<string, Record<string, any>>} */
    const right = {}
    works.forEach((work, index) => {
      const given = example.right?.[index] ?? {}
      if (work.ability === SORT) {
        const wanted = String(given.sort ?? '').toLowerCase()
        const sort = work.settings.sorts.find(
          (each) => each.key === given.sort || each.label.toLowerCase() === wanted,
        )
        right[work.uid] = { sort: sort?.uid ?? '' }
      } else if (work.ability === FILL) {
        right[work.uid] = {
          values: Object.entries(given.values ?? {}).map(([field, value]) => ({
            uid: newUid(),
            field,
            value,
          })),
          missing: [...(given.missing ?? [])],
        }
      } else if (work.ability === CHECK) {
        right[work.uid] = { points: { ...(given.points ?? {}) } }
      } else {
        right[work.uid] = {
          must_say: [...(given.must_say ?? [])],
          never_say: [...(given.never_say ?? [])],
          ...(work.ability === ANSWER ? { not_known: Boolean(given.not_known) } : {}),
        }
      }
    })
    return { uid: newUid(), text: example.text, right }
  })
  while (examples.length < NEEDED) examples.push(newExample())
  return {
    title: design.title ?? '',
    does: design.does ?? '',
    department: design.department ?? '',
    works,
    then: Boolean(design.then),
    lines: [...(design.lines ?? [])],
    never: [...(design.never ?? [])],
    schedule: design.schedule ?? null,
    credits_a_month: design.credits_a_month ?? 0,
    examples,
  }
}

const trimmed = (lines) => lines.map((line) => line.trim()).filter(Boolean)

/** The settings of one work as the server takes them. */
function settingsOf(work) {
  const settings = work.settings
  if (work.ability === SORT) {
    return {
      sorts: settings.sorts.map((sort) => ({
        ...(sort.key ? { key: sort.key } : {}),
        label: sort.label.trim(),
        means: sort.means.trim(),
        to_owner: Boolean(sort.to_owner),
      })),
    }
  }
  if (work.ability === WRITE) {
    return {
      plan: settings.plan,
      ...(Number.isInteger(settings.plan_version) ? { plan_version: settings.plan_version } : {}),
    }
  }
  if (work.ability === CHECK) {
    return {
      checklist: settings.checklist,
      ...(Number.isInteger(settings.checklist_version)
        ? { checklist_version: settings.checklist_version }
        : {}),
    }
  }
  if (work.ability === FILL) return { form: settings.form }
  return { longest: settings.longest }
}

/** The right answer of one example for one work, as the server takes it. */
function rightToSend(work, right) {
  const given = right ?? emptyRight(work.ability)
  if (work.ability === SORT) {
    const sort = work.settings.sorts.find((each) => each.uid === given.sort)
    return { sort: sort ? sort.key || sort.label.trim() : '' }
  }
  if (work.ability === FILL) {
    const values = Object.fromEntries(
      given.values
        .filter((each) => each.field && String(each.value ?? '').trim())
        .map((each) => [each.field, String(each.value).trim()]),
    )
    return { values, missing: [...given.missing] }
  }
  if (work.ability === CHECK) {
    return {
      points: Object.fromEntries(Object.entries(given.points).filter(([, state]) => state)),
    }
  }
  return {
    must_say: [...given.must_say],
    never_say: [...given.never_say],
    ...(work.ability === ANSWER ? { not_known: Boolean(given.not_known) } : {}),
  }
}

/**
 * The draft as the design the server checks. An example without a message is left out.
 * @param {Draft} draft
 * @returns {import('@/api/ownPosts.js').OwnPostDesign}
 */
export function designOf(draft) {
  const works = draft.works
  return {
    title: draft.title.trim(),
    does: draft.does.trim(),
    department: draft.department,
    works: works.map((work) => ({
      ability: /** @type {any} */ (work.ability),
      title: work.title.trim(),
      settings: settingsOf(work),
    })),
    then: draft.then ? thenPair(works) : null,
    lines: trimmed(draft.lines),
    never: trimmed(draft.never),
    schedule: works.some((work) => work.ability === WRITE) ? draft.schedule || null : null,
    credits_a_month: Number(draft.credits_a_month) || 0,
    examples: draft.examples
      .filter((example) => example.text.trim())
      .map((example) => ({
        text: example.text.trim(),
        right: works.map((work) => rightToSend(work, example.right[work.uid])),
      })),
  }
}

/** Whether an example has a message and every right answer the server needs. */
export function exampleReady(example, works) {
  if (!example.text.trim()) return false
  return works.every((work) => {
    const right = example.right[work.uid]
    if (work.ability === SORT) {
      return Boolean(right?.sort && work.settings.sorts.some((sort) => sort.uid === right.sort))
    }
    if (work.ability === CHECK) return Object.values(right?.points ?? {}).some(Boolean)
    return true
  })
}

/**
 * What stops a Save, in plain words; the server checks the rest and says so.
 * @param {Draft} draft
 * @returns {string[]}
 */
export function problemsOf(draft) {
  const problems = []
  const title = draft.title.trim()
  if (title.length < 3 || title.length > 60) problems.push('Give the post a title of 3 to 60 letters.')
  if (!draft.department) problems.push('Choose its department.')
  if (!draft.does.trim()) problems.push('Say in one line what it does.')
  if (!draft.works.length) problems.push('Choose one to three kinds of work.')
  if (draft.works.some((work) => !work.title.trim())) problems.push('Give each kind of work a name.')
  for (const work of draft.works) {
    if (work.ability !== SORT) continue
    const sorts = work.settings.sorts
    if (sorts.length < 2 || sorts.some((sort) => !sort.label.trim() || !sort.means.trim())) {
      problems.push('Each sort needs a name and a few words, and a sort work needs two at least.')
    }
  }
  return problems
}

export const useOwnPostsStore = defineStore('ownPosts', () => {
  const companyId = ref(null)
  /** @type {import('vue').ShallowRef<import('@/api/ownPosts.js').OwnPostForm | null>} */
  const form = shallowRef(null)
  /** @type {import('vue').ShallowRef<import('@/api/ownPosts.js').OwnPostLine[] | null>} */
  const posts = shallowRef(null)
  /** The post open on its page. */
  /** @type {import('vue').ShallowRef<import('@/api/ownPosts.js').OwnPostCard | null>} */
  const card = shallowRef(null)
  /** @type {import('vue').ShallowRef<Error | null>} */
  const error = shallowRef(null)

  function useCompany(id) {
    if (id !== companyId.value) {
      form.value = null
      posts.value = null
      card.value = null
    }
    companyId.value = id
  }

  /** @param {string} id */
  async function loadForm(id) {
    useCompany(id)
    error.value = null
    try {
      const found = await ownPosts.getOwnPostForm(id)
      if (id === companyId.value) form.value = found
    } catch (e) {
      if (id === companyId.value) error.value = /** @type {Error} */ (e)
    }
  }

  /** @param {string} id */
  async function loadList(id) {
    useCompany(id)
    const found = await ownPosts.listOwnPosts(id)
    if (id === companyId.value) posts.value = found.posts
    return found.posts
  }

  /**
   * @param {string} id
   * @param {string} key
   * @param {number | null} [version]
   */
  async function open(id, key, version = null) {
    useCompany(id)
    if (card.value?.key !== key) card.value = null
    const found = await ownPosts.getOwnPost(id, key, version)
    if (id === companyId.value) card.value = found
    return found
  }

  const close = () => (card.value = null)

  /** A text plan the owner just made from the form: it is offered at once. */
  function addPlan(line) {
    if (!form.value) return
    const others = form.value.plans.filter((each) => each.key !== line.key)
    form.value = { ...form.value, plans: [...others, line] }
  }

  function keep(found) {
    card.value = found
    return found
  }

  /**
   * **Save**: version 1 of a new post, or the next version of the open one.
   * @param {Draft} draft
   */
  async function save(draft) {
    const design = designOf(draft)
    const key = card.value?.key
    return keep(
      key
        ? await ownPosts.saveOwnPost(companyId.value, key, design)
        : await ownPosts.createOwnPost(companyId.value, design),
    )
  }

  /** The open version again (after its test). */
  async function reload() {
    if (!card.value) return null
    return keep(await ownPosts.getOwnPost(companyId.value, card.value.key, card.value.version))
  }

  const examPrice = () =>
    ownPosts.getExamPrice(companyId.value, card.value.key, card.value.version)
  const startExam = () => ownPosts.startExam(companyId.value, card.value.key, card.value.version)
  const add = async (name) =>
    keep(await ownPosts.addOwnPost(companyId.value, card.value.key, card.value.version, name))

  /** @param {number} version */
  const useVersion = async (version) =>
    keep(await ownPosts.useOwnPostVersion(companyId.value, card.value.key, version))

  /** **Mark a person**: somebody does this work; the open version stays as it is. */
  async function markPerson(name) {
    await markPersonOf(companyId.value, card.value.key, name)
    return reload()
  }

  return {
    companyId,
    form,
    posts,
    card,
    error,
    loadForm,
    loadList,
    open,
    close,
    addPlan,
    save,
    reload,
    examPrice,
    startExam,
    add,
    useVersion,
    markPerson,
  }
})
