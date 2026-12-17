/** Every page in Hindi (sprint 24): the dictionary covers the pages, and the words really change. */
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { afterEach, describe, expect, it } from 'vitest'

import words from '@/i18n/pages.hi.json'
import { inHindi, showPagesIn } from '@/lib/pageWords.js'

function vueFiles(folder) {
  return readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = join(folder, entry.name)
    if (entry.isDirectory()) return vueFiles(path)
    return entry.name.endsWith('.vue') ? [path] : []
  })
}

/** The plain texts between tags of a template: no interpolation, at least two words. */
function fixedTexts(path) {
  const template = readFileSync(path, 'utf8').match(/<template>([\s\S]*)<\/template>/)?.[1] ?? ''
  const markup = template.replace(/<!--[\s\S]*?-->/g, '').replace(/"[^"]*"/g, '""')
  return [...markup.matchAll(/>([^<>{}]+)</g)]
    .map((match) => match[1].replace(/\s+/g, ' ').trim())
    .filter((text) => /^[A-Z]/.test(text) && /[a-z] [A-Za-z]/.test(text))
    .filter((text) => !/[=;|]/.test(text))
}

const pages = [...vueFiles('src/views'), ...vueFiles('src/components')].filter(
  (path) => !path.includes('ControlRoom'),
)

afterEach(() => {
  showPagesIn(document.body, false)
  document.body.innerHTML = ''
})

describe('the words of the pages', () => {
  it.each(pages)('%s has a Hindi text for every fixed sentence', (path) => {
    const missing = fixedTexts(path).filter((text) => !(text in words))
    expect(missing).toEqual([])
  })

  it('keeps every part that changes', () => {
    for (const [english, hindi] of Object.entries(words)) {
      const parts = (text) => (text.match(/\{\d?\}/g) ?? []).length
      expect(parts(hindi), english).toBe(parts(english))
    }
  })

  it('puts names and numbers into the Hindi sentence', () => {
    expect(inHindi('Take Ravi away?')).toBe('Ravi को हटाएँ?')
    expect(inHindi('8 of 10 credits used this month.')).toBe(
      'इस महीने 10 में से 8 क्रेडिट लगे।',
    )
  })

  it('writes dates and times in Hindi, also inside a sentence (S29-11)', () => {
    expect(inHindi('10 Dec 2026')).toBe('10 दिसंबर 2026')
    expect(inHindi('18 Dec')).toBe('18 दिसंबर')
    expect(inHindi('at 9:10 am')).toBe('सुबह 9:10 बजे')
    expect(inHindi('at 11:36 pm')).toBe('रात 11:36 बजे')
    expect(inHindi('at 1:05 pm')).toBe('दोपहर 1:05 बजे')
    expect(inHindi('Payment: Invoice 3 on 7 Nov 2026')).toBe('Payment: Invoice 3 on 7 नवंबर 2026')
  })

  it('does not read "who owes you" the wrong way round (S29-11)', () => {
    expect(inHindi('Who owes you')).toBe('किससे पैसे लेने हैं')
    expect(inHindi('Who owes you')).not.toContain('देने')
  })

  it('translates a label with a name after it', () => {
    expect(inHindi('Money in · Nair Dental Care')).toBe('पैसा आया · Nair Dental Care')
    expect(inHindi('Customer owes you · Sunrise Travels')).toBe('ग्राहक पर बाकी · Sunrise Travels')
  })

  it('leaves what it does not know', () => {
    expect(inHindi('Lavender candle, the large one')).toBeNull()
    expect(inHindi('1,200')).toBeNull()
  })
})

const settled = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('a page that is shown', () => {
  it('changes to Hindi and back', () => {
    document.body.innerHTML = '<h1>Rules</h1><input placeholder="Name">'
    showPagesIn(document.body, true)
    expect(document.querySelector('h1').textContent).toBe('नियम')
    expect(document.querySelector('input').placeholder).toBe('नाम')
    showPagesIn(document.body, false)
    expect(document.querySelector('h1').textContent).toBe('Rules')
    expect(document.querySelector('input').placeholder).toBe('Name')
  })

  it('also changes what appears or changes later', async () => {
    showPagesIn(document.body, true)
    const line = document.createElement('p')
    line.textContent = 'Loading...'
    document.body.append(line)
    await settled()
    expect(line.textContent).toBe('आ रहा है...')
    line.firstChild.nodeValue = 'Saved.'
    await settled()
    expect(line.textContent).toBe('सेव हुआ।')
  })

  it('does not touch what a person wrote', () => {
    document.body.innerHTML = '<p data-own-words>Money</p><textarea>Money</textarea>'
    showPagesIn(document.body, true)
    expect(document.body.textContent).toBe('MoneyMoney')
  })
})
