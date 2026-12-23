import { mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import Select from 'primevue/select'
import { afterEach, describe, expect, it } from 'vitest'
import { reactive } from 'vue'

import OwnPostExamples from '@/components/control/own/OwnPostExamples.vue'
import { CHECK, FILL, draftFromDesign, emptyDraft, newWork } from '@/stores/ownPosts.js'

import { FORM, design } from '../../ownPosts.js'

let wrapper
afterEach(() => wrapper?.unmount())

function show(draft) {
  const model = reactive({ draft })
  wrapper = mount(OwnPostExamples, {
    props: {
      modelValue: model.draft,
      'onUpdate:modelValue': (value) => (model.draft = value),
      form: FORM,
    },
    global: { plugins: [PrimeVue] },
  })
  return model
}

const text = () => wrapper.text().replace(/\s+/g, ' ')

describe('the examples of an own post', () => {
  it('starts with five cards and says how many are ready', async () => {
    const model = show(draftFromDesign(design()))
    expect(wrapper.findAll('[data-example]')).toHaveLength(5)
    expect(wrapper.find('[data-ready]').text()).toBe('5 of 5 examples ready')

    model.draft.examples[2].text = ''
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-ready]').text()).toBe('4 of 5 examples ready')
    expect(wrapper.find('[data-example="3"]').text()).toContain('Not ready')
  })

  it('offers a right sort only from the post\'s own sorts', () => {
    show(draftFromDesign(design()))
    const choice = wrapper.find('[data-example="1"] [data-right="ab.sort"]').findComponent(Select)
    expect(choice.props('options').map((each) => each.label)).toEqual([
      'Price question',
      'Order',
      'Complaint',
      'Other',
    ])
  })

  it('asks the words a reply must say and must never say', () => {
    show(draftFromDesign(design()))
    const reply = wrapper.find('[data-example="1"] [data-right="ab.write"]')
    expect(reply.text()).toContain('Words the reply must say')
    expect(reply.text()).toContain('Words it must never say')
    expect(reply.text()).toContain('free')
    expect(reply.text()).toContain('guaranteed')
  })

  it('adds an example up to ten, and takes one away only above five', async () => {
    const model = show(draftFromDesign(design()))
    const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
    expect(button('Take this example away')).toBeUndefined()
    for (let more = 0; more < 5; more++) await button('Add an example').trigger('click')
    expect(model.draft.examples).toHaveLength(10)
    expect(button('Add an example')).toBeUndefined()
    await button('Take this example away').trigger('click')
    expect(model.draft.examples).toHaveLength(9)
  })

  it('asks the fields of a form and the points of a checklist in their own shape', async () => {
    const draft = emptyDraft()
    draft.works = [newWork(FILL, FORM), newWork(CHECK, FORM)]
    show(draft)
    await wrapper.vm.$nextTick()
    const card = wrapper.find('[data-example="1"]')
    expect(card.find('[data-right="ab.fill_form"]').text()).toContain('Still missing')
    const points = card.find('[data-right="ab.check"]').text()
    expect(points).toContain('A link to the file')
    expect(points).toContain('The length is right')
    expect(text()).toContain('0 of 5 examples ready')
  })
})
