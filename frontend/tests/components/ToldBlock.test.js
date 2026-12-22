import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { describe, expect, it, vi } from 'vitest'

import ToldBlock from '@/components/clients/ToldBlock.vue'

vi.mock('@/api/media.js', () => ({ contentUrl: (company, file) => `/file/${company}/${file}` }))
vi.mock('@/api/video.js', () => ({
  shotPictureUrl: (company, order, shot) => `/shot/${order}/${shot}`,
}))

const told = (more = {}) => ({
  mode: 'copy',
  language: 'en',
  may_edit: true,
  chosen: 'k1',
  options: [
    { consent_id: null, label: 'A standard AI voice' },
    { consent_id: 'k1', label: 'Copy of Asha (en)' },
  ],
  narration_file_id: 'n1',
  engine: 'chatterbox',
  picked_by_model: true,
  lines: [
    { id: 'L01', text: 'A shop opened.', seconds: 2.5, start: 0.5, end: 3, shots: [{ id: 'S01', kind: 'clip' }] },
    { id: 'L02', text: 'Tea was ready.', seconds: 2.5, start: 3.3, end: 5.8, shots: [] },
  ],
  ...more,
})

const mountIt = (value) =>
  mount(ToldBlock, {
    props: { told: value, companyId: 'c1', orderId: 'o1' },
    global: { plugins: [PrimeVue] },
  })

describe('ToldBlock', () => {
  it('shows the lines, their seconds and the picture of a line', () => {
    const box = mountIt(told())
    expect(box.text()).toContain('A shop opened.')
    expect(box.text()).toContain('2.5 s')
    expect(box.find('img').attributes('src')).toBe('/shot/o1/S01')
  })

  it('offers only the standard voice and the valid consents it was given', () => {
    const options = mountIt(told()).findAll('option')
    expect(options.map((each) => each.text())).toEqual(['A standard AI voice', 'Copy of Asha (en)'])
  })

  it('tells the page when the owner picks a voice or edits a line', async () => {
    const box = mountIt(told())
    await box.find('select').setValue('')
    expect(box.emitted('choose-voice')[0]).toEqual([null])
    await box.find('[aria-label="Edit line L02"]').trigger('click')
    await box.find('input').setValue('Tea was ready at six.')
    const save = box.findAll('button').find((each) => each.text() === 'Save the line')
    await save.trigger('click')
    expect(box.emitted('edit-line')[0]).toEqual(['L02', 'Tea was ready at six.'])
  })

  it('has no voice or edit buttons once the script is approved', () => {
    const box = mountIt(told({ may_edit: false, narration_file_id: null }))
    expect(box.find('select').exists()).toBe(false)
    expect(box.find('[aria-label="Edit line L01"]').exists()).toBe(false)
    expect(box.find('[aria-label="Play line L01"]').exists()).toBe(false)
  })

  it('plays one line from its own start', async () => {
    const box = mountIt(told())
    const audio = box.find('audio').element
    audio.play = vi.fn()
    await box.find('[aria-label="Play line L02"]').trigger('click')
    expect(audio.currentTime).toBe(3.3)
    expect(audio.play).toHaveBeenCalled()
  })
})
