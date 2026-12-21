import { flushPromises, mount } from '@vue/test-utils'
import PrimeVue from 'primevue/config'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import SpeakButton from '@/components/common/SpeakButton.vue'
import { agreed, joined, language } from '@/lib/speech.js'

/** The browser's recognizer, played by the test. */
class Ears {
  static all = []
  constructor() {
    Ears.all.push(this)
    this.start = vi.fn()
    this.stop = vi.fn(() => this.onend())
    this.abort = vi.fn(() => this.onend())
  }
  /** @param {[string, boolean][]} said words, and whether they are final */
  hear(...said) {
    const results = said.map(([transcript, isFinal]) => Object.assign([{ transcript }], { isFinal }))
    this.onresult({ resultIndex: 0, results })
  }
}

let wrapper

beforeEach(() => {
  Ears.all = []
  window.SpeechRecognition = Ears
  agreed.value = true
  language.value = 'hi-IN'
})

afterEach(() => {
  wrapper?.unmount()
  delete window.SpeechRecognition
})

function show(props = {}) {
  wrapper = mount(SpeakButton, {
    props: {
      modelValue: '',
      isSample: true,
      'onUpdate:modelValue': (modelValue) => wrapper.setProps({ modelValue }),
      ...props,
    },
    global: { plugins: [PrimeVue] },
  })
}

const button = (label) => wrapper.findAll('button').find((b) => b.text() === label)
async function click(label) {
  await button(label).trigger('click')
  await flushPromises()
}

describe('speaking instead of typing', () => {
  it('says where the sound goes before the first use, and listens only after a yes', async () => {
    agreed.value = false
    show()
    await click('Speak')
    expect(Ears.all).toHaveLength(0)
    expect(wrapper.text()).toContain('the browser sends the sound to Google')

    await click('No, I will type')
    expect(Ears.all).toHaveLength(0)

    await click('Speak')
    await click('OK, listen')
    expect(Ears.all[0].start).toHaveBeenCalledOnce()
    expect(Ears.all[0].lang).toBe('hi-IN')
    expect(localStorage.getItem('businessos.speech.agreed')).toBe('yes')
  })

  it('puts the words behind what is there, and shows what is not certain yet', async () => {
    show({ modelValue: 'Namaste.' })
    await click('Speak')
    Ears.all[0].hear(['मैं साबुन', false])
    await flushPromises()
    expect(wrapper.find('[role="status"]').text()).toBe('मैं साबुन')
    expect(wrapper.props('modelValue')).toBe('Namaste.')

    Ears.all[0].hear(['मैं साबुन बनाती हूँ', true])
    await flushPromises()
    expect(wrapper.props('modelValue')).toBe('Namaste. मैं साबुन बनाती हूँ')

    await click('Stop')
    expect(Ears.all[0].stop).toHaveBeenCalledOnce()
    expect(button('Speak')).toBeTruthy()
  })

  it('drops what comes in after the text was sent', async () => {
    show()
    await click('Speak')
    await wrapper.setProps({ disabled: true })
    expect(Ears.all[0].abort).toHaveBeenCalledOnce()
    Ears.all[0].hear(['late words', true])
    expect(wrapper.props('modelValue')).toBe('')
  })

  it('stops listening when the page is left', async () => {
    show()
    await click('Speak')
    wrapper.unmount()
    expect(Ears.all[0].abort).toHaveBeenCalledOnce()
  })

  it.each([
    ['not-allowed', 'may not use the microphone'],
    ['audio-capture', 'No microphone was found'],
    ['network', 'needs the internet'],
    ['something-new', 'Please try again, or type instead'],
  ])('says in plain words that %s went wrong', async (code, words) => {
    show()
    await click('Speak')
    Ears.all[0].onerror({ error: code })
    Ears.all[0].onend()
    await flushPromises()
    expect(wrapper.text()).toContain(words)
    expect(button('Speak')).toBeTruthy()
  })

  it('is not there in a real company', () => {
    show({ isSample: false })
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('says which browser can listen', () => {
    delete window.SpeechRecognition
    show()
    expect(wrapper.text()).toContain('This browser cannot listen')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('never makes the text longer than the box takes', () => {
    expect(joined('one', ' two  three ', 100)).toBe('one two three')
    expect(joined('one\n', 'two', 100)).toBe('one\ntwo')
    expect(joined('one', 'two', 5)).toBe('one t')
    expect(joined('one', '  ', 5)).toBe('one')
  })
})
