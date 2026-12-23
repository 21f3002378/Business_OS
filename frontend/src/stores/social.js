/** The Posts page (S46-11): settings, material and the month's plans, shared by its tabs. */

import { defineStore } from 'pinia'
import { computed, ref, shallowRef } from 'vue'

import { uploadFile } from '@/api/media.js'
import * as social from '@/api/social.js'

/** Where a photo of a product belongs in the media store (S46-04). */
export const PHOTO_OWNER = 'item'

/** "2027-01" → "2027-02". */
export function nextMonth(month) {
  const [year, number] = month.split('-').map(Number)
  return number === 12 ? `${year + 1}-01` : `${year}-${String(number + 1).padStart(2, '0')}`
}

/** The plan the month uses: the newest accepted one, else the newest proposal, else null. */
export function planInUse(plans) {
  if (!plans?.length) return null
  return (
    plans.find((each) => each.state === 'accepted') ??
    plans.find((each) => each.state === 'proposed') ??
    null
  )
}

/** Posts that stand on the calendar: neither skipped nor outdated. */
export const onCalendar = (post) => post.state !== 'skipped' && post.state !== 'outdated'

export const useSocialStore = defineStore('social', () => {
  const companyId = ref(null)
  /** @type {import('vue').ShallowRef<import('@/api/social.js').SocialSettings | null>} */
  const settings = shallowRef(null)
  /** @type {import('vue').ShallowRef<import('@/api/social.js').SocialChoices | null>} */
  const choices = shallowRef(null)
  /** @type {import('vue').ShallowRef<{ work: any[], clips: any[], products: any[] } | null>} */
  const material = shallowRef(null)
  /** @type {import('vue').ShallowRef<import('@/api/social.js').MonthPlans | null>} */
  const plans = shallowRef(null)
  /** @type {import('vue').ShallowRef<{ month: string, posts: any[] } | null>} */
  const calendar = shallowRef(null)
  /** @type {import('vue').ShallowRef<import('@/api/social.js').WeekPack | null>} */
  const week = shallowRef(null)
  /** @type {import('vue').ShallowRef<import('@/api/social.js').SocialNumbers | null>} */
  const numbers = shallowRef(null)
  /** The month asked for, "YYYY-MM"; null: this month, as the server counts it */
  const month = ref(null)
  /** This month, as the server said the first time */
  const thisMonth = ref(null)
  const loaded = ref(false)
  /** @type {import('vue').ShallowRef<Error | null>} */
  const error = shallowRef(null)

  const hasSettings = computed(
    () => Object.keys(settings.value?.platforms ?? {}).length > 0,
  )
  /** The two months the owner may plan: this one and the next. */
  const months = computed(() =>
    thisMonth.value ? [thisMonth.value, nextMonth(thisMonth.value)] : [],
  )

  function forget() {
    settings.value = choices.value = material.value = plans.value = null
    calendar.value = week.value = numbers.value = null
    month.value = thisMonth.value = null
    loaded.value = false
    error.value = null
  }

  /**
   * The settings and their choices: the page asks first, to know which tab to show.
   * @param {string} id
   */
  async function load(id) {
    if (id !== companyId.value) forget()
    companyId.value = id
    error.value = null
    try {
      const found = await social.getSettings(id)
      if (id !== companyId.value) return
      settings.value = found.settings
      choices.value = found.choices
      loaded.value = true
    } catch (e) {
      if (id === companyId.value) error.value = /** @type {Error} */ (e)
    }
  }

  /** @param {import('@/api/social.js').SocialSettings} values */
  async function save(values) {
    const kept = await social.saveSettings(companyId.value, values)
    settings.value = kept.settings
    choices.value = kept.choices
    return kept.settings
  }

  async function loadMaterial() {
    const id = companyId.value
    const found = await social.getMaterial(id)
    if (id === companyId.value) material.value = found
    return found
  }

  /** Replace one row of the material, where it stands. */
  function putRow(section, id, changes) {
    if (!material.value) return
    material.value = {
      ...material.value,
      [section]: material.value[section].map((row) =>
        row.id === id ? { ...row, ...changes } : row,
      ),
    }
  }

  /** @param {string} enquiryId @param {boolean} value */
  async function mayPost(enquiryId, value) {
    const done = await social.setMayPost(companyId.value, enquiryId, value)
    putRow('work', enquiryId, { may_post: done.value })
    return done.value
  }

  /** @param {string} itemId @param {string} text */
  async function about(itemId, text) {
    const done = await social.setAbout(companyId.value, itemId, text)
    putRow('products', itemId, { about: done.about })
    return done.about
  }

  /**
   * **Add photos**: each through the media store's upload in parts, then the material again.
   * @param {string} itemId
   * @param {File[]} files
   * @param {(done: number) => void} [onEach]
   */
  async function addPhotos(itemId, files, onEach) {
    let done = 0
    for (const file of files) {
      await uploadFile(companyId.value, file, {
        ownerType: PHOTO_OWNER,
        ownerId: itemId,
        role: 'main',
      })
      done += 1
      onEach?.(done)
    }
    await loadMaterial()
    return done
  }

  /** @param {string | null} [wanted] "YYYY-MM"; leave out for the month on screen */
  async function loadPlans(wanted = month.value) {
    const id = companyId.value
    const found = await social.getPlans(id, wanted ?? undefined)
    if (id !== companyId.value) return found
    plans.value = found
    thisMonth.value ??= found.month
    month.value = found.month
    return found
  }

  /** @param {string} wanted "YYYY-MM" */
  async function showMonth(wanted) {
    month.value = wanted
    plans.value = null
    return loadPlans(wanted)
  }

  /** **Plan the month** for the month on screen. */
  async function startPlan() {
    const wanted = month.value && month.value !== thisMonth.value ? month.value : undefined
    const answer = await social.startPlan(companyId.value, wanted)
    if (plans.value) plans.value = { ...plans.value, planning: true, task_id: answer.task_id }
    return answer
  }

  /** **Use this plan** with the ticked posts. @param {string} planId @param {string[]} postIds */
  async function accept(planId, postIds) {
    const plan = await social.acceptPlan(companyId.value, planId, postIds)
    if (plans.value) {
      // An older accepted plan of the month is outdated now; the server says so on the next look
      const others = plans.value.plans.map((each) => {
        if (each.id === plan.id) return plan
        return each.state === 'accepted' ? { ...each, state: 'outdated' } : each
      })
      plans.value = { ...plans.value, plans: others }
    }
    return plan
  }

  /** The month's posts in use, for the calendar. @param {string | null} [wanted] */
  async function loadCalendar(wanted = month.value) {
    const id = companyId.value
    const found = await social.getCalendar(id, wanted ?? undefined)
    if (id !== companyId.value) return found
    calendar.value = found
    thisMonth.value ??= found.month
    month.value ??= found.month
    return found
  }

  /** @param {string} monday */
  async function loadWeek(monday) {
    const id = companyId.value
    const found = await social.getWeek(id, monday)
    if (id === companyId.value) week.value = found
    return found
  }

  /** **Make this week's pack**. */
  const startWeek = () => social.startWeek(companyId.value)

  /** Put a post as the server answered it wherever it is shown. */
  function putPost(post) {
    const swap = (list) => list.map((each) => (each.id === post.id ? post : each))
    if (week.value) {
      const { posts, earlier } = week.value
      week.value = { ...week.value, posts: swap(posts), earlier: swap(earlier) }
    }
    if (calendar.value) calendar.value = { ...calendar.value, posts: swap(calendar.value.posts) }
    return post
  }

  /** **I posted it**. @param {string} postId @param {string | null} [link] */
  async function posted(postId, link = null) {
    return putPost(await social.markPosted(companyId.value, postId, link))
  }

  /** **Not this one**. @param {string} postId */
  async function skip(postId) {
    return putPost(await social.skipPost(companyId.value, postId))
  }

  /** **Write again**: false when Nikhil is writing it already. @param {string} postId */
  async function writeAgain(postId) {
    const answer = await social.writeAgain(companyId.value, postId)
    putPost(answer.post)
    return answer.asked
  }

  /** **Show the price**. @param {string} postId @param {boolean} value */
  async function showPrice(postId, value) {
    return putPost(await social.setShowPrice(companyId.value, postId, value))
  }

  async function loadNumbers() {
    const id = companyId.value
    const found = await social.getNumbers(id)
    if (id === companyId.value) numbers.value = found
    return found
  }

  /** @param {{ file_name: string, content_base64: string, sheet?: string | null }} body */
  const lookAtExport = (body) => social.lookAtExport(companyId.value, body)
  /** @param {{ file_name: string, content_base64: string, sheet?: string | null }} body */
  const saveExport = (body) => social.saveExport(companyId.value, body)

  return {
    companyId,
    calendar,
    week,
    numbers,
    loadCalendar,
    loadWeek,
    startWeek,
    putPost,
    posted,
    skip,
    writeAgain,
    showPrice,
    loadNumbers,
    lookAtExport,
    saveExport,
    settings,
    choices,
    material,
    plans,
    month,
    thisMonth,
    months,
    loaded,
    error,
    hasSettings,
    load,
    save,
    loadMaterial,
    mayPost,
    about,
    addPhotos,
    loadPlans,
    showMonth,
    startPlan,
    accept,
    forget,
  }
})
