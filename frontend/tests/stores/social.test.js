import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { uploadFile } from '@/api/media.js'
import * as api from '@/api/social.js'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, MATERIAL, NUMBERS, SETTINGS, monthOf, packPost, plan, weekOf } from '../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  saveSettings: vi.fn(),
  getMaterial: vi.fn(),
  setMayPost: vi.fn(),
  setAbout: vi.fn(),
  startPlan: vi.fn(),
  getPlans: vi.fn(),
  acceptPlan: vi.fn(),
  getCalendar: vi.fn(),
  getWeek: vi.fn(),
  startWeek: vi.fn(),
  markPosted: vi.fn(),
  skipPost: vi.fn(),
  writeAgain: vi.fn(),
  setShowPrice: vi.fn(),
  getNumbers: vi.fn(),
  lookAtExport: vi.fn(),
  saveExport: vi.fn(),
}))
vi.mock('@/api/media.js', () => ({ uploadFile: vi.fn() }))

let social

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  social = useSocialStore()
  api.getSettings.mockResolvedValue({ settings: null, choices: CHOICES })
})

describe('the social store', () => {
  it('knows when nothing is set yet, and keeps what Save answered', async () => {
    await social.load('c1')
    expect(social.loaded).toBe(true)
    expect(social.hasSettings).toBe(false)

    api.saveSettings.mockResolvedValue({ settings: SETTINGS, choices: CHOICES })
    await social.save(SETTINGS)
    expect(api.saveSettings).toHaveBeenCalledWith('c1', SETTINGS)
    expect(social.hasSettings).toBe(true)
  })

  it('forgets the last company when another is shown', async () => {
    api.getMaterial.mockResolvedValue(MATERIAL)
    await social.load('c1')
    await social.loadMaterial()
    api.getSettings.mockReturnValue(new Promise(() => {}))
    social.load('c2')
    expect(social.material).toBeNull()
    expect(social.loaded).toBe(false)
  })

  it('switches May be posted on one row only', async () => {
    api.getMaterial.mockResolvedValue(MATERIAL)
    api.setMayPost.mockResolvedValue({ enquiry_id: 'o1', value: true })
    await social.load('c1')
    await social.loadMaterial()
    await social.mayPost('o1', true)
    expect(api.setMayPost).toHaveBeenCalledWith('c1', 'o1', true)
    expect(social.material.work.map((each) => each.may_post)).toEqual([true, true])
  })

  it('uploads photos as files of the product, then reads the material again', async () => {
    api.getMaterial.mockResolvedValue(MATERIAL)
    uploadFile.mockResolvedValue({ id: 'm1' })
    await social.load('c1')
    const files = [new File(['a'], 'a.jpg'), new File(['b'], 'b.jpg')]
    const seen = []
    expect(await social.addPhotos('i1', files, (done) => seen.push(done))).toBe(2)
    expect(uploadFile).toHaveBeenCalledWith('c1', files[0], {
      ownerType: 'item',
      ownerId: 'i1',
      role: 'main',
    })
    expect(seen).toEqual([1, 2])
    expect(api.getMaterial).toHaveBeenCalledTimes(1)
  })

  it('remembers this month and asks for the next one by name', async () => {
    api.getPlans.mockResolvedValueOnce(monthOf([], { month: '2026-12' }))
    await social.load('c1')
    await social.loadPlans()
    expect(api.getPlans).toHaveBeenCalledWith('c1', undefined)
    expect(social.months).toEqual(['2026-12', '2027-01'])

    api.getPlans.mockResolvedValueOnce(monthOf([]))
    api.startPlan.mockResolvedValue({ task_id: 't1', started: true })
    await social.showMonth('2027-01')
    expect(api.getPlans).toHaveBeenLastCalledWith('c1', '2027-01')
    await social.startPlan()
    expect(api.startPlan).toHaveBeenCalledWith('c1', '2027-01')
    expect(social.plans.planning).toBe(true)
  })

  it('plans the rest of this month without naming it', async () => {
    api.getPlans.mockResolvedValue(monthOf([], { month: '2026-12' }))
    api.startPlan.mockResolvedValue({ task_id: 't1', started: true })
    await social.load('c1')
    await social.loadPlans()
    await social.startPlan()
    expect(api.startPlan).toHaveBeenCalledWith('c1', undefined)
  })

  it('puts the accepted plan in place and makes the older one outdated', async () => {
    const older = plan({ id: 'old', state: 'accepted' })
    api.getPlans.mockResolvedValue(monthOf([plan(), older]))
    api.acceptPlan.mockResolvedValue(plan({ state: 'accepted' }))
    await social.load('c1')
    await social.loadPlans()
    await social.accept('plan1', ['p1', 'p2'])
    expect(api.acceptPlan).toHaveBeenCalledWith('c1', 'plan1', ['p1', 'p2'])
    expect(social.plans.plans.map((each) => each.state)).toEqual(['accepted', 'outdated'])
  })

  it('puts a pressed post in the week and in the calendar', async () => {
    await social.load('c1')
    api.getWeek.mockResolvedValue(weekOf([packPost()], { earlier: [packPost({ id: 'old' })] }))
    api.getCalendar.mockResolvedValue({ month: '2027-01', posts: [packPost()] })
    await social.loadWeek('2027-01-11')
    await social.loadCalendar()
    expect(api.getWeek).toHaveBeenCalledWith('c1', '2027-01-11')
    expect(social.month).toBe('2027-01')

    api.markPosted.mockResolvedValue(packPost({ state: 'posted' }))
    await social.posted('p1', 'https://example.com/p')
    expect(api.markPosted).toHaveBeenCalledWith('c1', 'p1', 'https://example.com/p')
    expect(social.week.posts[0].state).toBe('posted')
    expect(social.calendar.posts[0].state).toBe('posted')

    api.skipPost.mockResolvedValue(packPost({ id: 'old', state: 'skipped' }))
    await social.skip('old')
    expect(social.week.earlier[0].state).toBe('skipped')

    api.writeAgain.mockResolvedValue({ asked: true, post: packPost({ state: 'posted', writing: true }) })
    expect(await social.writeAgain('p1')).toBe(true)
    expect(social.week.posts[0].writing).toBe(true)

    api.setShowPrice.mockResolvedValue(packPost({ show_price: true }))
    await social.showPrice('p1', true)
    expect(api.setShowPrice).toHaveBeenCalledWith('c1', 'p1', true)
    expect(social.calendar.posts[0].show_price).toBe(true)
  })

  it('reads the numbers and sends exports for the company on screen', async () => {
    await social.load('c1')
    api.getNumbers.mockResolvedValue(NUMBERS)
    await social.loadNumbers()
    expect(social.numbers).toEqual(NUMBERS)
    const body = { file_name: 'a.csv', content_base64: 'QQ==', sheet: null }
    await social.lookAtExport(body)
    await social.saveExport(body)
    expect(api.lookAtExport).toHaveBeenCalledWith('c1', body)
    expect(api.saveExport).toHaveBeenCalledWith('c1', body)
    await social.startWeek()
    expect(api.startWeek).toHaveBeenCalledWith('c1')
  })
})
