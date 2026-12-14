/**
 * Made-up content of the drafts. The sentences of the employees are like the ones the app really
 * writes, the questions are the fixed sentences from the board of sprint 9.
 */

export const COMPANY = 'Sitara Candles'

export const DEPARTMENTS = [
  ['leadership', 'Leadership'],
  ['inventory', 'Inventory'],
  ['procurement', 'Procurement'],
  ['production', 'Production'],
  ['sales', 'Sales'],
  ['finance', 'Finance'],
].map(([key, name]) => ({ id: key, key, name }))

export const MEMBERS = [
  {
    id: 'aditi', name: 'Aditi', title: 'CEO', kind: 'ai', departmentId: 'leadership', shirt: '#1f7a5c',
    next: 'Tomorrow, 8:00: morning brief',
    last: { title: 'Morning brief', when: 'today, 8:00', says: 'Nothing is urgent. Soy wax will be the first thing to run out.' },
    mission: 'Keeps an eye on the whole company, gives work to the others, and asks you before anything important.',
    does: ['Prepares a restock with Isha, Neha and Rohan', 'Writes the morning brief', 'Proposes whom to hire'],
    never: ['Pays or orders without your rule or your yes', 'Changes her own rules'],
    trust: 'Asks before every order', done: 31, right: 30,
  },
  {
    id: 'isha', name: 'Isha', title: 'Inventory Manager', kind: 'ai', departmentId: 'inventory', managerId: 'aditi', shirt: '#3f7fb5', extra: 'phones',
    next: 'Monday, 8:00: stock report',
    last: { title: 'Stock report', when: 'Monday, 8:02', says: 'All goods are enough for at least 12 days.' },
    mission: 'Watches what is on the shelves and says in time what runs low.',
    does: ['Looks at the stock every Monday at 8:00', 'Says how many days each thing lasts'],
    never: ['Orders anything', 'Changes a number in the stock by guessing'],
    trust: 'May work alone, because nothing is spent', done: 24, right: 24,
  },
  {
    id: 'neha', name: 'Neha', title: 'Procurement Manager', kind: 'ai', departmentId: 'procurement', managerId: 'aditi', shirt: '#d9773f', extra: 'cap',
    next: 'When Aditi asks',
    last: { title: 'Purchase plan', when: '1 December', says: 'Buy gift boxes and printed labels now, because they run out within 11 days.' },
    mission: 'Finds out what to buy, from whom, and when it arrives.',
    does: ['Compares the sellers', 'Plans how much is needed for 30 days'],
    never: ['Orders anything without your yes'],
    trust: 'Asks before every order', done: 11, right: 10,
  },
  {
    id: 'kabir', name: 'Kabir', title: 'Sales Manager', kind: 'ai', departmentId: 'sales', managerId: 'aditi', shirt: '#5a9e6f', extra: 'tie', noJob: true,
    next: 'Nobody has given Kabir a job yet',
    mission: 'Has no job yet. You can give him one with "Hire somebody".',
    does: [], never: [], trust: 'No work, so no rules', done: 0, right: 0,
  },
  {
    id: 'rohan', name: 'Rohan', title: 'Finance Manager', kind: 'ai', departmentId: 'finance', managerId: 'aditi', shirt: '#7a68ac', extra: 'glasses',
    next: 'Monday, 8:30: money report',
    last: { title: 'Payment reminders', when: 'Thursday, 9:00', says: 'Two customers are late, together ₹6,200. The texts are ready to send.' },
    mission: 'Watches the money: what came in, what went out, and who still owes you.',
    does: ['Checks before each purchase if there is enough', 'Writes friendly reminders', 'Writes the money report'],
    never: ['Pays anybody', 'Sends a message to a customer'],
    trust: 'May work alone, because nothing is spent', done: 27, right: 26,
  },
  {
    id: 'ravi', name: 'Ravi', title: 'Production Lead', kind: 'human', departmentId: 'production', managerId: 'aditi', shirt: '#c2587a',
    next: 'Friday: 40 rose candles',
    last: { title: '25 jasmine candles', when: 'Tuesday', says: 'Done. Two broke while cooling.' },
    work: [
      { title: '40 rose candles', until: 'Friday', state: 'Says: started' },
      { title: 'Clean the melting pots', until: 'Saturday', state: 'Not started' },
    ],
  },
]

export const NUMBERS = {
  inventory: { value: '6 days', label: 'of soy wax left', urgent: true },
  procurement: { value: '2', label: 'orders on the way' },
  production: { value: '40', label: 'candles until Friday' },
  sales: { value: '12', label: 'orders this week' },
  finance: { value: '₹18,400', label: 'not paid yet' },
  leadership: { value: 'Nothing', label: 'waits for you' },
}

// --- The restock that can be played -------------------------------------------------------

const ROUNDS = [
  { kilos: 84, amount: '₹26,880', left: '₹1,31,120' },
  { kilos: 42, amount: '₹13,440', left: '₹1,44,560' },
]
const ASKS = {
  isha: 'Please look at the stock. What runs low, and what can we still make?',
  neha: 'Please plan what to buy, from whom, and when it arrives.',
  rohan: 'Please check if there is enough money for this.',
}

/** Every step: what the strip says, who does what, which note flies, and what was said. */
export function restock(decisions) {
  const steps = [
    { say: 'Nobody works now. Each desk says what comes next.', states: {}, lines: [] },
    {
      say: 'You ask Aditi to prepare a restock.',
      states: { aditi: ['working', 'reads what you want'] },
      fly: [['you', 'aditi']],
      lines: [{ from: null, to: 'aditi', kind: 'started', text: 'You asked for a restock.', at: '10:02' }],
      time: 1700,
    },
    {
      say: 'Aditi asks Isha to look at the stock.',
      states: { aditi: ['with_colleagues', 'waits for Isha'], isha: ['working', 'looks at the stock'] },
      pairs: [['aditi', 'isha']],
      fly: [['aditi', 'isha']],
      lines: [{ from: 'aditi', to: 'isha', text: ASKS.isha, at: '10:02' }],
      time: 3600,
    },
  ]
  const answerOfIsha = { from: 'isha', to: 'aditi', text: 'Soy wax runs out first: 23 kg is left, and that lasts 6 days.', at: '10:02' }
  const answers = [...decisions, null].slice(0, 3)
  for (const [index, decision] of answers.entries()) {
    const round = ROUNDS[Math.min(index, 1)]
    const time = `10:0${3 + index * 2}`
    const again = index > 0
    steps.push(
      {
        say: again ? 'Aditi asks Neha for a smaller plan.' : 'Isha answers. Now Aditi asks Neha for a plan.',
        states: { aditi: ['with_colleagues', 'waits for Neha'], neha: ['working', 'plans what to buy'] },
        pairs: [['aditi', 'neha']],
        fly: again ? [['aditi', 'neha']] : [['isha', 'aditi'], ['aditi', 'neha']],
        lines: [...(again ? [] : [answerOfIsha]), { from: 'aditi', to: 'neha', text: again ? 'Please plan again. The owner wrote: "Half of the wax is enough."' : ASKS.neha, at: time }],
        time: 3800,
      },
      {
        say: 'Neha has a plan. Rohan checks the money.',
        states: { aditi: ['with_colleagues', 'waits for Rohan'], rohan: ['working', 'checks the money'] },
        pairs: [['aditi', 'rohan']],
        fly: [['neha', 'aditi'], ['aditi', 'rohan']],
        lines: [
          { from: 'neha', to: 'aditi', text: `Buy ${round.kilos} kg of soy wax from Saat Rang Wax Traders. It arrives in 5 days, before the wax runs out.`, at: time },
          { from: 'aditi', to: 'rohan', text: ASKS.rohan, at: time },
        ],
        time: 3800,
      },
      {
        say: 'Rohan says yes. Aditi writes the request for you.',
        states: { aditi: ['working', 'writes the request'] },
        fly: [['rohan', 'aditi']],
        lines: [{ from: 'rohan', to: 'aditi', text: `Yes, there is enough: after this purchase of ${round.amount}, ${round.left} is left.`, at: time }],
        time: 2200,
      },
      {
        say: 'Aditi needs your yes. Until then nothing is ordered.',
        states: { aditi: ['waits_for_you', 'needs your yes'] },
        fly: [['aditi', 'you']],
        lines: [{ from: 'aditi', to: null, text: `Order ${round.kilos} kg of soy wax from Saat Rang Wax Traders for a total of ${round.amount}.`, at: time }],
        ask: round,
        time: 0,
      },
    )
    if (!decision) break
    const told = {
      yes: { say: `Done. The order for ${round.amount} is written down.`, owner: 'Yes.', end: `Ordered 1 item from 1 supplier for ${round.amount}.` },
      no: { say: 'You said no. Nothing was ordered.', owner: 'No. We still have wax at home.', end: 'You said no: "We still have wax at home." Nothing was done.' },
      change: { say: 'You want a change. Aditi starts again.', owner: 'Please change it: "Half of the wax is enough."' },
    }[decision]
    steps.push({
      say: told.say,
      states: told.end ? {} : { aditi: ['working', 'reads your change'] },
      fly: [['you', 'aditi']],
      lines: [
        { from: null, to: 'aditi', text: told.owner, at: `10:0${4 + index * 2}` },
        ...(told.end ? [{ from: 'aditi', to: null, kind: 'done', text: told.end, at: `10:0${4 + index * 2}` }] : []),
      ],
      ordered: decision === 'yes' ? round : undefined,
      time: told.end ? 0 : 1700,
      end: Boolean(told.end),
    })
    if (told.end) break
  }
  return steps
}

// --- Older talks --------------------------------------------------------------------------

export const OLDER = [
  {
    id: 'reminders', title: 'Payment reminders', when: 'Thursday, 9:00', who: ['rohan'],
    lines: [
      { from: null, to: 'rohan', kind: 'started', text: 'Every Thursday at 9:00', at: '9:00', clock: true },
      { from: 'rohan', to: null, kind: 'done', text: 'Two customers are late, together ₹6,200. The texts are ready to send.', at: '9:01' },
    ],
  },
  {
    id: 'december', title: 'Restock', when: '1 December', who: ['aditi', 'isha', 'neha', 'rohan'],
    lines: [
      { from: null, to: 'aditi', kind: 'started', text: 'You asked for a restock.', at: '17:20' },
      { from: 'aditi', to: 'isha', text: ASKS.isha, at: '17:20' },
      { from: 'isha', to: 'aditi', text: 'Gift boxes last only 11 days, and nothing is on order yet.', at: '17:20' },
      { from: 'aditi', to: 'neha', text: ASKS.neha, at: '17:21' },
      { from: 'neha', to: 'aditi', text: 'Buy gift boxes and printed labels now, because they run out within 11 days.', at: '17:21' },
      { from: 'aditi', to: 'rohan', text: ASKS.rohan, at: '17:21' },
      { from: 'rohan', to: 'aditi', text: 'Yes, there is enough: after this purchase of ₹8,162, ₹1,64,310 is left.', at: '17:22' },
      { from: 'aditi', to: null, text: 'Order gift boxes and printed labels from Kaanch Ghar Jars and Boxes for a total of ₹8,162.', at: '17:22' },
      { from: null, to: 'aditi', text: 'Yes.', at: '17:40' },
      { from: 'aditi', to: null, kind: 'done', text: 'Ordered 2 items from 1 supplier for ₹8,162.', at: '17:40' },
    ],
  },
]

// --- Talking to Aditi (sprint 10) ---------------------------------------------------------

export const READY = [
  {
    key: 'next', ask: 'What should I do next?', looks: ['Looks at the stock', 'Looks at open bills'],
    says: ['Two things are worth doing today.', '1. Soy wax lasts only 6 days, and new wax needs 5 days to arrive.', '2. Two customers are late, together ₹6,200.'],
    sources: ['Stock', 'Open bills'],
    offers: [['restock', 'Prepare a restock', 10], ['soon', 'Write the reminders', 2]],
  },
  {
    key: 'free', ask: 'How much money is free?', looks: ['Looks at the money'],
    says: ['₹1,58,000 is free.', 'You have ₹1,92,000 in hand. ₹4,000 of it belongs to customers who paid before, and you always keep ₹30,000.'],
    sources: ['Money'], offers: [],
  },
  {
    key: 'owes', ask: 'Who owes me money?', looks: ['Looks at open bills'],
    says: ['₹18,400 is open. Two bills are late:', 'Anand Gift Shop, ₹4,300, 9 days late.', 'Meera Events, ₹1,900, 3 days late.'],
    sources: ['Open bills'], offers: [['soon', 'Write the reminders', 2]],
  },
  {
    key: 'best', ask: 'What sells best?', looks: ['Looks at the sales'],
    says: ['The rose jar candle: 64 sold in 30 days, 22 more than in the 30 days before.', 'The plain pillar candle sold only 3 times. I do not know why, nobody has written down a reason.'],
    sources: ['Sales'], offers: [],
  },
]

/** Writing down (sprint 11). */
export const SENTENCE = 'Bought 5 kg wax for 900 from the wax seller, paid cash'
export const UNDERSTOOD = {
  title: 'Bought', rows: [['What', '5 kg soy wax'], ['For', '₹900, paid'], ['When', 'Today']],
  question: 'Which wax seller?', answers: ['Saat Rang Wax Traders', 'A new seller'],
  effects: [['Soy wax', '23 kg', '28 kg'], ['Money in hand', '₹1,92,000', '₹1,91,100']],
}

/** Credits (sprint 13). */
export const WALLET = [
  ['Monday', 'Stock report', 'Isha', -2],
  ['Monday', 'Money report', 'Rohan', -2],
  ['Thursday', 'Payment reminders', 'Rohan', -2],
  ['7 December', 'Stock report', 'Isha', -2],
  ['1 December', 'Restock', 'Aditi and 3 colleagues', -10],
  ['1 December', 'Free credits at the start', '', 100],
]
