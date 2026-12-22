import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import ListenButton from '@/components/common/ListenButton.vue'
import { sayRequest } from '@/lib/readAloud.js'
import { forgetFrame } from '@/lib/speech.js'

import {
  makeApproval,
  makeHire,
  makeInvoiceRequest,
  makeQuoteRequest,
  makeReminders,
} from '../helpers.js'

const voice = (lang, localService) => ({ lang, localService, name: `${lang} ${localService}` })

let wrapper
let voices

beforeEach(() => {
  voices = [voice('hi-IN', false), voice('en-IN', true)]
  window.speechSynthesis = Object.assign(new EventTarget(), {
    getVoices: () => voices,
    speak: vi.fn(),
    cancel: vi.fn(),
  })
  globalThis.SpeechSynthesisUtterance = class {
    constructor(text) {
      this.text = text
    }
  }
})

afterEach(() => {
  wrapper?.unmount()
  forgetFrame()
  vi.restoreAllMocks()
  vi.useRealTimers()
  delete window.speechSynthesis
  delete globalThis.SpeechSynthesisUtterance
})

const spoken = () => window.speechSynthesis.speak.mock.calls.map(([part]) => part)
const labels = () => wrapper.findAll('button').map((b) => b.text())
function show(isSample = true) {
  wrapper = mount(ListenButton, {
    props: { sentences: (lang) => sayRequest(makeApproval(), 'Aditi', lang), isSample },
    global: { plugins: [PrimeVue] },
  })
}
const say = (approval, lang = 'en-IN') =>
  sayRequest(approval, 'Aditi', lang)
    .map(({ text }) => text)
    .join(' ')

describe('reading a request aloud', () => {
  it('reads every sentence, and stops with one click', async () => {
    show()
    expect(labels()).toEqual(['Listen in Hindi', 'Listen in English'])
    await wrapper.findAll('button')[0].trigger('click')

    expect(spoken().length).toBeGreaterThan(3)
    expect(spoken()[0].lang).toBe('hi-IN')
    expect(labels()).toEqual(['Stop reading'])

    await wrapper.find('button').trigger('click')
    expect(window.speechSynthesis.cancel).toHaveBeenCalled()
    expect(labels()).toEqual(['Listen in Hindi', 'Listen in English'])
  })

  it('is ready again when it has read everything', async () => {
    show()
    await wrapper.findAll('button')[1].trigger('click')
    spoken().at(-1).onend()
    await flushPromises()
    expect(labels()).toHaveLength(2)
  })

  it('sends nothing of a real company to a voice from the internet', () => {
    show(false)
    expect(labels()).toEqual(['Listen in English'])
  })

  it('shows its buttons when the browser knows its voices', async () => {
    voices = []
    show()
    expect(labels()).toEqual([])
    voices = [voice('hi-IN', false)]
    window.speechSynthesis.dispatchEvent(new Event('voiceschanged'))
    await flushPromises()
    expect(labels()).toEqual(['Listen in Hindi'])
  })

  it('finds the Hindi voice that Chrome forgot, and reads with it', async () => {
    vi.useFakeTimers()
    voices = [voice('en-IN', true)]
    const inside = {
      speechSynthesis: Object.assign(new EventTarget(), {
        getVoices: () => [voice('hi-IN', false), voice('en-IN', true)],
        speak: vi.fn(),
        cancel: vi.fn(),
      }),
      SpeechSynthesisUtterance: globalThis.SpeechSynthesisUtterance,
    }
    vi.spyOn(HTMLIFrameElement.prototype, 'contentWindow', 'get').mockReturnValue(inside)
    show()
    expect(labels()).toEqual(['Listen in English'])

    await vi.advanceTimersByTimeAsync(1000)
    expect(labels()).toEqual(['Listen in Hindi', 'Listen in English'])
    await wrapper.findAll('button')[0].trigger('click')
    expect(inside.speechSynthesis.speak).toHaveBeenCalled()
    expect(window.speechSynthesis.speak).not.toHaveBeenCalled()
    await wrapper.find('button').trigger('click')
    expect(inside.speechSynthesis.cancel).toHaveBeenCalled()
  })

  it('does not look for voices from the internet in a real company', async () => {
    vi.useFakeTimers()
    const look = vi.spyOn(document, 'createElement')
    show(false)
    await vi.advanceTimersByTimeAsync(2000)
    expect(look).not.toHaveBeenCalledWith('iframe')
  })
})

describe('what is said', () => {
  it('has who asks, what for, what it costs and what is left', () => {
    const words = say(makeApproval())
    expect(words).toContain('Aditi asks you if we may order supplies.')
    expect(words).toContain(
      'From Deccan Wax: 12.5 kilos Soy wax. That costs 300 rupees and 50 paise, and it comes by 18 December.',
    )
    expect(words).toContain('Everything together costs 404 rupees and 50 paise.')
    expect(words).toContain('After this, 395 rupees and 50 paise is left')
    expect(words).toContain('Nothing happens before you decide.')
  })

  it('says the same numbers in Hindi', () => {
    const words = say(makeApproval(), 'hi-IN')
    expect(words).toContain('Deccan Wax से: 12.5 किलो Soy wax। इसका खर्च 300 रुपये और 50 पैसे है')
    expect(words).toContain('18 दिसंबर')
    expect(words).toContain('395 रुपये और 50 पैसे बचेंगे')
  })

  it('says when money would be missing, and every warning', () => {
    const card = makeApproval()
    card.card.money.left_minor = -100000
    card.card.over_limit = ['₹404.50 is above your limit of ₹300.']
    card.card.warnings = ['The price went up.']
    const words = say(card)
    expect(words).toContain('Careful: after this, 1,000 rupees is missing.')
    expect(words).toContain('Please note 2 things. ₹404.50 is above your limit of ₹300. The price went up.')
    expect(say(card, 'hi-IN')).toContain('The price went up.')
  })

  it('reads a quote, an invoice, reminders and a hire', () => {
    const quote = say(makeQuoteRequest())
    expect(quote).toContain('Website page, 7 pages: 49,000 rupees.')
    expect(quote).toContain('The total is 1,15,000 rupees, paid in 3 parts.')
    expect(quote).toContain('You have no price for this')
    expect(say(makeInvoiceRequest())).toContain(
      'an invoice for Green Leaf Cafe over 38,333 rupees, to be paid by 28 December',
    )
    expect(say(makeReminders())).toContain('remind one customer to pay. Meera owes 500 rupees.')
    expect(say(makeHire())).toContain('if Priya may start here as Payments Clerk')
    for (const make of [makeQuoteRequest, makeInvoiceRequest, makeReminders, makeHire]) {
      expect(say(make(), 'hi-IN')).not.toMatch(/undefined|NaN|null/)
    }
  })
})
