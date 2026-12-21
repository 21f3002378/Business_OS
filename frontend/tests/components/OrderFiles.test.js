import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import { changeRole, listMedia } from '@/api/media.js'
import OrderFiles from '@/components/clients/OrderFiles.vue'

vi.mock('@/api/media.js', () => ({
  listMedia: vi.fn(),
  changeRole: vi.fn(),
  uploadFile: vi.fn(),
  contentUrl: (company, id) => `/media/${company}/${id}`,
}))

const file = {
  id: 'f1',
  name: 'talk.mp4',
  role: 'unknown',
  kind: 'video',
  size: 150 * 1024 * 1024,
  duration: 185,
  state: 'ready',
  created_at: '2026-12-21T10:00:00Z',
  shape: '1920x1080',
}

const open = async () => {
  listMedia.mockResolvedValue({ files: [file], roles: ['unknown', 'main', 'extra'] })
  const view = mount(OrderFiles, {
    props: { companyId: 'c1', orderId: 'o1' },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
  return view
}

describe('OrderFiles', () => {
  it('shows the length, the shape and the size of each file in plain words', async () => {
    const view = await open()
    expect(view.text()).toContain('talk.mp4')
    expect(view.text()).toContain('Video · 3:05 · 1920x1080 · 150 MB')
  })

  it('lets the owner say what a file is', async () => {
    changeRole.mockResolvedValue({ role: 'main' })
    const view = await open()
    await view.find('select').setValue('main')
    expect(changeRole).toHaveBeenCalledWith('c1', 'f1', 'main')
  })

  it('says so when there is nothing yet', async () => {
    listMedia.mockResolvedValue({ files: [], roles: [] })
    const view = mount(OrderFiles, {
      props: { companyId: 'c1', orderId: 'o1' },
      global: { plugins: [PrimeVue] },
    })
    await flushPromises()
    expect(view.text()).toContain('No files yet.')
  })
})
