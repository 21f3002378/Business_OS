import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as forms from '@/api/forms.js'
import OrderFormPanel from '@/components/control/OrderFormPanel.vue'

vi.mock('@/api/forms.js')

const mountPanel = () =>
  mount(OrderFormPanel, { props: { companyId: 'c1' }, global: { plugins: [PrimeVue] } })

describe('the order form, read only (S34-04)', () => {
  beforeEach(() => vi.resetAllMocks())

  it('shows the questions in order, whether each is needed, the options and the hint', async () => {
    forms.getOrderForm.mockResolvedValue({
      key: 'order',
      title: 'Video order',
      version: 2,
      fields: [
        { key: 'what', label: 'What kind of video', kind: 'choice', required: true, options: ['reel', 'youtube_video'] },
        { key: 'material', label: 'Where the footage is', kind: 'web_link', hint: 'A link to the folder' },
      ],
    })
    const wrapper = mountPanel()
    await flushPromises()

    const items = wrapper.findAll('li').map((li) => li.text())
    expect(items[0]).toContain('What kind of video')
    expect(items[0]).toContain('Needed')
    expect(items[0]).toContain('reel · youtube video')
    expect(items[1]).toContain('If the client wants')
    expect(items[1]).toContain('A link to the folder')
    expect(wrapper.text()).toContain('version 2')
    expect(wrapper.find('input').exists()).toBe(false)
  })

  it('shows the section of a question and when it is asked (S38-03)', async () => {
    forms.getOrderForm.mockResolvedValue({
      key: 'order',
      title: 'Video order',
      version: 1,
      sections: [{ key: 'shorts', title: 'Short clips' }],
      fields: [
        { key: 'kind', label: 'What kind of video', kind: 'choice', required: true, options: ['shorts', 'podcast'] },
        {
          key: 'shorts_count',
          label: 'How many shorts',
          kind: 'choice',
          required: true,
          options: ['one', 'three'],
          section: 'shorts',
          show_when: { field: 'kind', in: ['shorts'] },
        },
      ],
    })
    const wrapper = mountPanel()
    await flushPromises()

    const items = wrapper.findAll('li').map((li) => li.text())
    expect(items[0]).not.toContain('Short clips')
    expect(items[1]).toContain('Short clips')
    expect(items[1]).toContain('Only when What kind of video is shorts')
  })

  it('says when there is no form yet', async () => {
    forms.getOrderForm.mockRejectedValue(Object.assign(new Error('gone'), { status: 404 }))
    const wrapper = mountPanel()
    await flushPromises()
    expect(wrapper.text()).toContain('No order form yet')
    expect(wrapper.text()).not.toContain('gone')
  })
})
