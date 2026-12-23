import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '@/api/client.js'
import * as api from '@/api/social.js'
import PostCard from '@/components/social/PostCard.vue'
import { useSocialStore } from '@/stores/social.js'

import { packPost, weekOf } from '../../social.js'

vi.mock('@/api/social.js', () => ({
  markPosted: vi.fn(),
  skipPost: vi.fn(),
  writeAgain: vi.fn(),
  setShowPrice: vi.fn(),
}))

let social

beforeEach(() => {
  vi.resetAllMocks()
  setActivePinia(createPinia())
  social = useSocialStore()
  social.companyId = 'c1'
})

/** The card as the week shows it: it reads the post from the store, as WeekPack does. */
function open(post) {
  social.week = weekOf([post])
  return mount(
    {
      components: { PostCard },
      template: '<PostCard :post="post" />',
      computed: { post: () => social.week.posts[0] },
    },
    { global: { plugins: [PrimeVue] } },
  )
}

const press = (wrapper, label) => wrapper.findAll('button').find((each) => each.text() === label)

describe('PostCard', () => {
  it('shows the file and each text with a copy button', async () => {
    const wrapper = open(packPost())
    expect(wrapper.find('video').attributes('preload')).toBe('none')
    expect(wrapper.find('video').attributes('src')).toBe('/api/v1/x/f9/content')
    expect(wrapper.findAll('h4').map((each) => each.text())).toEqual(['Caption', 'Hashtags'])
    expect(wrapper.find('button[aria-label="Copy Caption"]').exists()).toBe(true)
    expect(wrapper.text()).toContain('#maths #school')
    expect(wrapper.find('a[download]').attributes('href')).toBe('/api/v1/x/f9/content')
  })

  it('copies a text', async () => {
    const writeText = vi.fn(async () => {})
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    const wrapper = open(packPost())
    await wrapper.find('button[aria-label="Copy Caption"]').trigger('click')
    await flushPromises()
    expect(writeText).toHaveBeenCalledWith('Fractions made easy in one minute.')
    expect(wrapper.text()).toContain('Now paste it into your post.')
  })

  it('opens the delivered work when it is not in the app', () => {
    const wrapper = open(packPost({ files: [], link: 'https://example.com/work' }))
    const link = wrapper.find('a[target=_blank]')
    expect(link.text()).toBe('Open the delivered work')
    expect(link.attributes('href')).toBe('https://example.com/work')
  })

  it('marks I posted it with the link, and shows the post as posted', async () => {
    api.markPosted.mockResolvedValue(
      packPost({ state: 'posted', state_label: 'Posted', posted_link: 'https://insta.example/p/1' }),
    )
    const wrapper = open(packPost())
    await press(wrapper, 'I posted it').trigger('click')
    await wrapper.find('input[type=url]').setValue(' https://insta.example/p/1 ')
    await wrapper.find('form.mark').trigger('submit')
    await flushPromises()
    expect(api.markPosted).toHaveBeenCalledWith('c1', 'p1', 'https://insta.example/p/1')
    expect(wrapper.text()).toContain('You posted it.')
    expect(press(wrapper, 'I posted it')).toBeUndefined()
  })

  it('marks it without a link, and shows a wrong link', async () => {
    api.markPosted.mockRejectedValueOnce(
      new ApiError(422, 'validation_failed', 'x', [{ field: 'link', message: 'This is no web address.' }]),
    )
    const wrapper = open(packPost())
    await press(wrapper, 'I posted it').trigger('click')
    await wrapper.find('input[type=url]').setValue('nonsense')
    await wrapper.find('form.mark').trigger('submit')
    await flushPromises()
    expect(wrapper.text()).toContain('This is no web address.')

    api.markPosted.mockResolvedValue(packPost({ state: 'posted', state_label: 'Posted' }))
    await wrapper.find('input[type=url]').setValue('')
    await wrapper.find('form.mark').trigger('submit')
    await flushPromises()
    expect(api.markPosted).toHaveBeenLastCalledWith('c1', 'p1', null)
  })

  it('says why a post waits, and offers no I posted it before its texts', () => {
    const wrapper = open(
      packPost({
        state: 'waiting_for_clip',
        state_label: 'Waits for the clip',
        texts: {},
        files: [],
        new_clip: true,
        note: 'Waits for the video team.',
      }),
    )
    expect(wrapper.find('.note').text()).toBe('Waits for the video team.')
    expect(wrapper.text()).toContain('No texts yet.')
    expect(press(wrapper, 'I posted it')).toBeUndefined()
    expect(press(wrapper, 'Not this one')).toBeTruthy()
  })

  it('says when Nikhil is writing', () => {
    const wrapper = open(packPost({ state: 'planned', texts: {}, writing: true }))
    expect(wrapper.text()).toContain('Nikhil is writing the texts…')
  })

  it('leaves a post out only after asking', async () => {
    api.skipPost.mockResolvedValue(packPost({ state: 'skipped', state_label: 'Not used' }))
    const wrapper = open(packPost())
    await press(wrapper, 'Not this one').trigger('click')
    expect(api.skipPost).not.toHaveBeenCalled()
    expect(wrapper.text()).toContain('Leave this post out?')
    await press(wrapper, 'Yes, leave it out').trigger('click')
    await flushPromises()
    expect(api.skipPost).toHaveBeenCalledWith('c1', 'p1')
    expect(wrapper.text()).toContain('Not used')
  })

  it('asks Nikhil to write again, once', async () => {
    api.writeAgain.mockResolvedValue({ asked: false, post: packPost({ writing: true }) })
    const wrapper = open(packPost())
    await press(wrapper, 'Write again').trigger('click')
    await flushPromises()
    expect(api.writeAgain).toHaveBeenCalledWith('c1', 'p1')
    expect(wrapper.text()).toContain('Nikhil is writing them already.')
    expect(press(wrapper, 'Write again').attributes('disabled')).toBeDefined()
  })

  it('shows the price tick only for a product', async () => {
    expect(open(packPost()).text()).not.toContain('Show the price')

    const product = packPost({
      material: {
        ...packPost().material,
        kind: 'photo',
        source: { type: 'item', id: 'i1', file_ids: [], link: null },
      },
    })
    api.setShowPrice.mockResolvedValue({ ...product, show_price: true, writing: true })
    const wrapper = open(product)
    await wrapper.find('input[type=checkbox]').setValue(true)
    await flushPromises()
    expect(api.setShowPrice).toHaveBeenCalledWith('c1', 'p1', true)
    expect(wrapper.text()).toContain('Nikhil is writing the texts…')
  })
})
