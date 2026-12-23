import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import ExportUpload from '@/components/social/ExportUpload.vue'
import { useSocialStore } from '@/stores/social.js'

import { NUMBERS } from '../../social.js'

vi.mock('@/api/social.js', () => ({ lookAtExport: vi.fn(), saveExport: vi.fn() }))
vi.mock('@/api/analysis.js', () => ({ fileAsText: vi.fn(async () => 'QUJD') }))

const LOOK = {
  platform: 'youtube',
  platform_name: 'YouTube',
  file_name: 'Table data.csv',
  sheet: null,
  sheet_names: [],
  columns: [
    { key: 'video_title', label: 'Video title', kind: 'text' },
    { key: 'views', label: 'Views', kind: 'number' },
  ],
  rows: [
    ['Maths lesson in 10 minutes', 1200],
    ['Diet talk', 800],
  ],
  row_count: 12,
  problems: ['The Total row was left out.'],
}

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  useSocialStore().companyId = 'c1'
})

function open() {
  return mount(ExportUpload, { props: { hints: NUMBERS.hints }, global: { plugins: [PrimeVue] } })
}

async function pick(wrapper, name = 'Table data.csv') {
  const input = wrapper.find('input[type=file]')
  Object.defineProperty(input.element, 'files', { value: [new File(['a'], name)] })
  await input.trigger('change')
  await flushPromises()
}

describe('ExportUpload', () => {
  it('shows the hints, looks at the file, then saves it', async () => {
    api.lookAtExport.mockResolvedValue(LOOK)
    api.saveExport.mockResolvedValue({ sheet_id: 's1', platform: 'youtube', name: 'Table data', row_count: 12 })
    const wrapper = open()
    expect(wrapper.text()).toContain('upload the file Table data.csv')
    await pick(wrapper)
    expect(api.lookAtExport).toHaveBeenCalledWith('c1', {
      file_name: 'Table data.csv',
      content_base64: 'QUJD',
      sheet: null,
    })
    expect(wrapper.text()).toContain('An export of YouTube')
    expect(wrapper.text()).toContain('12 rows')
    expect(wrapper.findAll('th').map((each) => each.text())).toEqual(['Video title', 'Views'])
    expect(wrapper.text()).toContain('The Total row was left out.')
    expect(api.saveExport).not.toHaveBeenCalled()

    await wrapper.findAll('button').find((each) => each.text() === 'Save').trigger('click')
    await flushPromises()
    expect(api.saveExport).toHaveBeenCalledWith('c1', {
      file_name: 'Table data.csv',
      content_base64: 'QUJD',
      sheet: null,
    })
    expect(wrapper.emitted('saved')[0][0].sheet_id).toBe('s1')
    expect(wrapper.find('.look').exists()).toBe(false)
  })

  it('says when a plain sheet is no export, and saves nothing', async () => {
    api.lookAtExport.mockRejectedValue(
      new ApiError(422, 'not_an_export', 'This does not look like an export of YouTube, Instagram or LinkedIn.'),
    )
    const wrapper = open()
    await pick(wrapper, 'prices.csv')
    expect(wrapper.text()).toContain('This does not look like an export of YouTube, Instagram or LinkedIn.')
    expect(wrapper.find('.look').exists()).toBe(false)
    expect(api.saveExport).not.toHaveBeenCalled()
  })

  it('looks at another sheet of a workbook', async () => {
    const workbook = (sheet) => ({
      ...LOOK,
      platform: 'linkedin',
      platform_name: 'LinkedIn',
      sheet,
      sheet_names: ['Metrics', 'All posts'],
    })
    api.lookAtExport
      .mockResolvedValueOnce(workbook('Metrics'))
      .mockResolvedValue(workbook('All posts'))
    const wrapper = open()
    await pick(wrapper, 'linkedin.xlsx')
    wrapper.findComponent(Select).vm.$emit('update:modelValue', 'All posts')
    await flushPromises()
    expect(api.lookAtExport).toHaveBeenLastCalledWith('c1', expect.objectContaining({ sheet: 'All posts' }))
  })

  it('goes back without saving', async () => {
    api.lookAtExport.mockResolvedValue(LOOK)
    const wrapper = open()
    await pick(wrapper)
    await wrapper.findAll('button').find((each) => each.text() === 'Back').trigger('click')
    expect(wrapper.find('.look').exists()).toBe(false)
    expect(wrapper.find('input[type=file]').exists()).toBe(true)
  })
})
