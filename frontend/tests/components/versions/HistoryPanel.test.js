import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import { getHistory, goBack } from '@/api/definitions.js'
import HistoryPanel from '@/components/versions/HistoryPanel.vue'

import { historyLine, QUOTE_HISTORY } from '../../definitions.js'

vi.mock('@/api/definitions.js', () => ({ getHistory: vi.fn(), goBack: vi.fn() }))

let wrapper

beforeEach(() => {
  vi.resetAllMocks()
  getHistory.mockResolvedValue(QUOTE_HISTORY)
})

afterEach(() => wrapper?.unmount())

async function show(props = {}) {
  wrapper = mount(HistoryPanel, {
    props: { companyId: 'c1', kind: 'workflow', itemKey: 'quote', startOpen: true, ...props },
    global: { plugins: [PrimeVue] },
  })
  await flushPromises()
}

const text = () => wrapper.text().replace(/\s+/g, ' ')
const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)

describe('the history of a version', () => {
  it('shows each version newest first, who made it, when, and what changed', async () => {
    await show()
    expect(getHistory).toHaveBeenCalledWith('c1', 'workflow', 'quote')
    const versions = wrapper.findAll('ol.versions > li').map((li) => li.text().replace(/\s+/g, ' '))
    expect(versions[0]).toContain('Version 2, yours, 23 Dec, by you')
    expect(versions[0]).toContain('In use')
    expect(versions[0]).toContain('Follow up after: 5 instead of 7.')
    expect(versions[1]).toContain('Version 1, as it came, 22 Dec')
    expect(versions[1]).not.toContain('by you')
    // The version in use has no Go back
    expect(button('Go back to version 2')).toBeUndefined()
    expect(button('Go back to version 1')).toBeDefined()
  })

  it('asks the server only when it is opened', async () => {
    await show({ startOpen: false })
    expect(getHistory).not.toHaveBeenCalled()
    await button('History').trigger('click')
    await flushPromises()
    expect(getHistory).toHaveBeenCalledTimes(1)
    expect(text()).toContain('Version 2, yours')
  })

  it('goes back after a confirm, with one press, and tells the new version', async () => {
    goBack.mockResolvedValue({
      kind: 'workflow',
      key: 'quote',
      from_version: 2,
      to_version: 1,
      new_version: 3,
    })
    await show()
    await button('Go back to version 1').trigger('click')
    expect(text()).toContain(
      'Version 3 will be the same as version 1. Runs started before keep theirs.',
    )
    expect(goBack).not.toHaveBeenCalled()

    getHistory.mockResolvedValue({
      ...QUOTE_HISTORY,
      history: [historyLine(3, { in_use: true, state_label: 'In use' }), ...QUOTE_HISTORY.history],
    })
    const yes = button('Yes, go back to version 1')
    await yes.trigger('click')
    await yes.trigger('click')
    await flushPromises()

    expect(goBack).toHaveBeenCalledTimes(1)
    expect(goBack).toHaveBeenCalledWith('c1', 'workflow', 'quote', 1)
    expect(text()).toContain('Version 3 is the same as version 1.')
    expect(wrapper.emitted('went-back')[0][0].new_version).toBe(3)
    expect(getHistory).toHaveBeenCalledTimes(2)
  })

  it('shows the server’s refusal and keeps the confirm open', async () => {
    goBack.mockRejectedValue(new ApiError(422, 'version_in_use', 'This is the version in use.'))
    await show()
    await button('Go back to version 1').trigger('click')
    await button('Yes, go back to version 1').trigger('click')
    await flushPromises()
    expect(text()).toContain('This is the version in use.')
    expect(button('Back')).toBeDefined()
    expect(wrapper.emitted('went-back')).toBeUndefined()
  })

  it('says that a post goes back as a draft, and shows its exam', async () => {
    getHistory.mockResolvedValue({
      kind: 'post',
      key: 'own_1',
      history: [
        historyLine(2, { in_use: true, state_label: 'On probation' }),
        historyLine(1, { exam: { right: 5, tried: 5, dangerous: 0 } }),
      ],
    })
    await show({ kind: 'post', itemKey: 'own_1' })
    expect(text()).toContain('Tested with your examples: 5 of 5 right.')
    await button('Go back to version 1').trigger('click')
    expect(text()).toContain('Version 3 will be a draft with the words of version 1.')
  })

  it('hides Go back when asked, and takes more buttons for a version', async () => {
    wrapper = mount(HistoryPanel, {
      props: { companyId: 'c1', kind: 'post', itemKey: 'own_1', startOpen: true, canGoBack: false },
      slots: { actions: '<template #actions="{ line }"><button>Use {{ line.version }}</button></template>' },
      global: { plugins: [PrimeVue] },
    })
    await flushPromises()
    expect(button('Go back to version 1')).toBeUndefined()
    expect(button('Use 1')).toBeDefined()
  })

  it('asks again when the reload key changes', async () => {
    await show()
    await wrapper.setProps({ reloadKey: 1 })
    await flushPromises()
    expect(getHistory).toHaveBeenCalledTimes(2)
  })
})
