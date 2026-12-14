/**
 * What is said about a request when the owner listens to it. Only code writes these
 * sentences, from the numbers on the card (decision D81).
 */

import { countOf } from '@/lib/clientWork.js'

const MONTHS = {
  'hi-IN': 'जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर'.split(' '),
  'en-IN':
    'January February March April May June July August September October November December'.split(
      ' ',
    ),
}
const UNITS = {
  'hi-IN': { kg: 'किलो', g: 'ग्राम', l: 'लीटर', ml: 'मिलीलीटर', pcs: 'पीस' },
  'en-IN': { kg: 'kilos', g: 'grams', l: 'litres', ml: 'millilitres', pcs: 'pieces' },
}

const WORDS = {
  'en-IN': {
    rupees: (rupees, paise) => `${rupees} rupees${paise ? ` and ${paise} paise` : ''}`,
    day: (day, month) => `${day} ${month}`,
    buy: (who) => `${who} asks you if we may order supplies.`,
    from: (supplier, lines, total, day) =>
      `From ${supplier}: ${lines}. That costs ${total}, and it comes by ${day}.`,
    total: (total) => `Everything together costs ${total}.`,
    left: (left) => `After this, ${left} is left for the business.`,
    missing: (left) => `Careful: after this, ${left} is missing.`,
    quote: (who, client) => `${who} prepared a quote for ${client}.`,
    work: (name, count, total) => `${name}, ${count}: ${total}.`,
    discount: (percent) => `The client gets a discount of ${percent} percent.`,
    quoteTotal: (total, parts) =>
      `The total is ${total}${parts > 1 ? `, paid in ${parts} parts` : ''}.`,
    invoice: (who, client, total, day) =>
      `${who} prepared an invoice for ${client} over ${total}, to be paid by ${day}.`,
    remind: (who, count) =>
      `${who} wants to remind ${count === 1 ? 'one customer' : `${count} customers`} to pay.`,
    owes: (name, amount) => `${name} owes ${amount}.`,
    hire: (who, name, title) =>
      `${who} asks you if ${name} may start here as ${title}. At first, ${name} asks you before every change.`,
    warnings: (count) => `Please note ${count === 1 ? 'one thing' : `${count} things`}.`,
    decide: 'Nothing happens before you decide. Please press a button.',
  },
  'hi-IN': {
    rupees: (rupees, paise) => `${rupees} रुपये${paise ? ` और ${paise} पैसे` : ''}`,
    day: (day, month) => `${day} ${month}`,
    buy: (who) => `${who} का सवाल है: क्या हम सामान मंगवा सकते हैं?`,
    from: (supplier, lines, total, day) =>
      `${supplier} से: ${lines}। इसका खर्च ${total} है, और यह ${day} तक आ जाएगा।`,
    total: (total) => `कुल खर्च ${total} है।`,
    left: (left) => `इसके बाद बिज़नेस के लिए ${left} बचेंगे।`,
    missing: (left) => `ध्यान दीजिए, इसके बाद ${left} कम पड़ेंगे।`,
    quote: (who, client) => `${who} ने ${client} के लिए कोटेशन तैयार किया है।`,
    work: (name, count, total) => `${name}, ${count}: ${total}।`,
    discount: (percent) => `ग्राहक को ${percent} प्रतिशत की छूट मिलेगी।`,
    quoteTotal: (total, parts) =>
      `कुल ${total} है${parts > 1 ? `, जो ${parts} हिस्सों में मिलेगा` : ''}।`,
    invoice: (who, client, total, day) =>
      `${who} ने ${client} के लिए ${total} का बिल तैयार किया है। पैसे ${day} तक आने चाहिए।`,
    remind: (who, count) => `${who} ने ${count} ग्राहक को पैसे की याद दिलाने की इजाज़त मांगी है।`,
    owes: (name, amount) => `${name} को ${amount} देने हैं।`,
    hire: (who, name, title) =>
      `${who} का सवाल है: क्या ${name} यहाँ ${title} का काम शुरू करें? शुरू में हर बदलाव से पहले आपसे पूछा जाएगा।`,
    warnings: (count) => `${count} बात पर ध्यान दीजिए। यह अंग्रेज़ी में लिखी है।`,
    decide: 'जब तक आप फ़ैसला नहीं करते, कुछ नहीं होगा। कृपया एक बटन दबाइए।',
  },
}

/**
 * @param {import('@/api/approvals.js').Approval} approval
 * @param {string} who who asks
 * @param {'hi-IN' | 'en-IN'} lang
 * @returns {{ lang: string, text: string }[]} one entry for each sentence
 */
export function sayRequest(approval, who, lang) {
  const { card } = approval
  const say = WORDS[lang]
  const money = (minor) => {
    const whole = Math.trunc(Math.abs(minor) / 100)
    return say.rupees(new Intl.NumberFormat('en-IN').format(whole), Math.abs(minor) % 100)
  }
  const day = (iso) => say.day(Number(iso.slice(8, 10)), MONTHS[lang][Number(iso.slice(5, 7)) - 1])
  const amount = (line) => `${line.quantity} ${UNITS[lang][line.unit] ?? line.unit} ${line.name}`

  const said = []
  if (card.orders) {
    said.push(say.buy(who))
    for (const order of card.orders) {
      const lines = order.lines.map(amount).join(', ')
      said.push(say.from(order.supplier_name, lines, money(order.total_minor), day(order.arrives_on)))
    }
    if (card.orders.length > 1) said.push(say.total(money(approval.amount_minor)))
  } else if (card.quote) {
    said.push(say.quote(who, card.quote.client))
    for (const line of card.quote.lines) {
      said.push(say.work(line.name, countOf(line.quantity, line.unit), money(line.total_minor)))
    }
    if (card.quote.discount_percent) said.push(say.discount(card.quote.discount_percent))
    said.push(say.quoteTotal(money(card.quote.total_minor), card.quote.parts.length))
  } else if (card.invoice) {
    const { client, amount_minor: owed, pay_by: until } = card.invoice
    said.push(say.invoice(who, client, money(owed), day(until)))
  } else if (card.reminders) {
    said.push(say.remind(who, card.reminders.length))
    said.push(...card.reminders.map((each) => say.owes(each.name, money(each.late_minor))))
  } else if (card.work) {
    said.push(say.hire(who, card.name, card.title))
  }
  if (card.money) {
    const left = card.money.left_minor
    said.push(left < 0 ? say.missing(money(left)) : say.left(money(left)))
  }

  const warnings = [...(card.over_limit ?? []), ...(card.warnings ?? [])]
  const sentences = said.map((text) => ({ lang, text }))
  if (warnings.length) {
    sentences.push({ lang, text: say.warnings(warnings.length) })
    // These stand on the card in English, also with the client's own words
    sentences.push(...warnings.map((text) => ({ lang: 'en-IN', text })))
  }
  if (card.question) sentences.push({ lang: 'en-IN', text: card.question })
  return [...sentences, { lang, text: say.decide }]
}
