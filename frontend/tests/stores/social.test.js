import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { uploadFile } from '@/api/media.js'
import * as api from '@/api/social.js'
import { useSocialStore } from '@/stores/social.js'

import { CHOICES, MATERIAL, SETTINGS, monthOf, plan } from '../social.js'

vi.mock('@/api/social.js', () => ({
  getSettings: vi.fn(),
  saveSettings: vi.fn(),
  getMaterial: vi.fn(),
  setMayPost: vi.fn(),
  setAbout: vi.fn(),
  startPlan: vi.fn(),
  getPlans: vi.fn(),
  acceptPlan: vi.fn(),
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
})
