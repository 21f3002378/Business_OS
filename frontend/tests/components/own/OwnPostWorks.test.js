import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { reactive } from 'vue'

import OwnPostWorks from '@/components/control/own/OwnPostWorks.vue'
import { draftFromDesign, emptyDraft } from '@/stores/ownPosts.js'

import { FORM, design } from '../../ownPosts.js'

vi.mock('@/api/definitions.js', () => ({ newTextPlan: vi.fn(), changeList: vi.fn() }))

let wrapper

beforeEach(() => setActivePinia(createPinia()))
afterEach(() => wrapper?.unmount())

function show(draft = emptyDraft()) {
  const model = reactive({ draft })
  wrapper = mount(OwnPostWorks, {
    props: {
      modelValue: model.draft,
      'onUpdate:modelValue': (value) => (model.draft = value),
      form: FORM,
      companyId: 'c-sample',
    },
    global: { plugins: [PrimeVue] },
  })
  return model
}

const tick = async (ability) => {
  await wrapper.find(`[data-ability="${ability}"] input`).setValue(true)
}
const text = () => wrapper.text().replace(/\s+/g, ' ')

describe('what an own post does', () => {
  it('shows each kind of work with its help line and our score', () => {
    show()
    expect(text()).toContain('Sort a message')
    expect(text()).toContain('Sort a message: one line of help.')
    expect(wrapper.find('[data-ability="ab.sort"]').text()).toContain('Tested: 19 of 20')
  })

  it('takes at most three kinds of work', async () => {
    const model = show()
    await tick('ab.sort')
    await tick('ab.write')
    await tick('ab.fill_form')
    expect(model.draft.works.map((work) => work.ability)).toEqual(['ab.sort', 'ab.write', 'ab.fill_form'])
    expect(wrapper.find('[data-ability="ab.check"] input').element.disabled).toBe(true)
    expect(text()).toContain('3 kinds of work is the most.')
    // Each opens its settings, filled to start with
    expect(wrapper.findAll('[data-work]')).toHaveLength(3)
    expect(model.draft.works[2].settings).toEqual({ form: 'order' })
  })

  it('offers "then write a reply" only for a sort followed by a write', async () => {
    show()
    await tick('ab.sort')
    expect(text()).not.toContain('Then write a reply with what it sorted')
    await tick('ab.answer')
    expect(text()).not.toContain('Then write a reply with what it sorted')
    await tick('ab.write')
    expect(text()).toContain('Then write a reply with what it sorted')
  })

  it('offers a schedule only for a writing work', async () => {
    const model = show()
    await tick('ab.sort')
    expect(text()).not.toContain('When it writes by itself')
    await tick('ab.write')
    expect(text()).toContain('When it writes by itself')
    model.draft.schedule = 'every_day'
    // Unticking the write takes the schedule and the reply away
    model.draft.then = true
    await wrapper.find('[data-ability="ab.write"] input').setValue(false)
    expect(model.draft.schedule).toBeNull()
    expect(model.draft.then).toBe(false)
  })

  it('lets the owner add a sort, up to eight', async () => {
    const model = show(draftFromDesign(design()))
    const add = () => wrapper.findAll('button').find((b) => b.text() === 'Add a sort')
    expect(model.draft.works[0].settings.sorts).toHaveLength(4)
    for (let more = 0; more < 4; more++) await add().trigger('click')
    expect(model.draft.works[0].settings.sorts).toHaveLength(8)
    expect(add()).toBeUndefined()
  })

  it('shows our text plans and yours, and a new choice drops the pinned version', async () => {
    const model = show(draftFromDesign(design()))
    const picker = wrapper.find('[data-work="ab.write"]').findComponent(Select)
    expect(picker.props('options').map((each) => each.label)).toEqual([
      'Ours: A short reply',
      'Yours: Instagram reply',
    ])
    picker.vm.$emit('update:modelValue', 'short_reply')
    expect(model.draft.works[1].settings).toEqual({ plan: 'short_reply' })
  })
})
