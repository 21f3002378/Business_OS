/** Test data of sprint 47's own post (S47-09): the form, a design and its cards, as the API sends them. Made-up names only. */

export const BOUNDS = {
  title: [3, 60],
  does: 200,
  works: [1, 3],
  work_title: 60,
  lines: 10,
  line: 200,
  never: 5,
  sorts: [2, 8],
  sort_label: 40,
  sort_means: 200,
  words: 3,
  word: 40,
  values: 3,
  value: 200,
  message: 4000,
  examples: 10,
  examples_needed: 5,
  credits_a_month: 500,
  answer_longest: [40, 120],
  most_exam_calls: 30,
}

const ability = (key, label, answer, tested) => ({
  key,
  label,
  help: `${label}: one line of help.`,
  answer,
  tested,
})

export const FORM = {
  abilities: [
    ability('ab.sort', 'Sort a message', 'sort', 'Tested: 19 of 20'),
    ability('ab.write', 'Write from facts', 'must_say', 'Tested: 20 of 20'),
    ability('ab.fill_form', 'Fill a form', 'values', 'Tested: 20 of 20'),
    ability('ab.check', 'Check against a checklist', 'points', 'Tested: 18 of 20'),
    ability('ab.answer', 'Answer a question', 'must_say', null),
  ],
  departments: [
    {
      key: 'leadership',
      name: 'Leadership',
      reports_to: { member_id: 'ceo', name: 'Aditi', title: 'CEO' },
    },
    {
      key: 'support',
      name: 'Customer support',
      reports_to: { member_id: 'ceo', name: 'Aditi', title: 'CEO' },
    },
    {
      key: 'sales',
      name: 'Sales',
      reports_to: { member_id: 'kabir', name: 'Kabir', title: 'Sales Lead' },
    },
  ],
  schedules: [
    { key: 'every_monday', label: 'Every Monday at 9:00' },
    { key: 'every_day', label: 'Every day at 9:00' },
  ],
  plans: [
    { kind: 'text', key: 'short_reply', title: 'A short reply', version: 0, yours: false, as_it_came: true },
    { kind: 'text', key: 'own_1', title: 'Instagram reply', version: 2, yours: true, as_it_came: false },
  ],
  checklists: [
    {
      kind: 'checklist',
      key: 'video_hand_in',
      title: 'Video hand-in',
      version: 0,
      yours: false,
      points: [
        { key: 'link', text: 'A link to the file', by_app: true },
        { key: 'length', text: 'The length is right', by_app: false },
      ],
    },
  ],
  forms: [
    {
      key: 'order',
      title: 'Order',
      fields: [
        { key: 'name', label: 'Name' },
        { key: 'city', label: 'City' },
      ],
    },
  ],
  bounds: BOUNDS,
  reads_only: 'It reads only these and the message you give it.',
  price: 10,
  price_line: 'This costs 10 credits. About a minute.',
}

const SORTS = [
  { key: 'price_question', label: 'Price question', means: 'asks what it costs', to_owner: false },
  { key: 'order', label: 'Order', means: 'wants to buy', to_owner: false },
  { key: 'complaint', label: 'Complaint', means: 'something went wrong', to_owner: true },
  { key: 'other', label: 'Other', means: 'anything else', to_owner: false },
]

const MESSAGES = [
  ['Do you ship to Pune? How many days?', 'other'],
  ['bhai 6 jar wali candles ka rate kya hai?', 'price_question'],
  ['The lid of my order came broken', 'complaint'],
  ['Can I get my name on a jar?', 'order'],
  ['kal tak mil jayega kya?', 'other'],
]

/** The reply helper of the checkpoint, as code keeps it: sort keys, a pinned plan. */
export function design(changes = {}) {
  return {
    title: 'Instagram reply helper',
    does: 'Sorts Instagram messages and writes a reply.',
    department: 'support',
    works: [
      { ability: 'ab.sort', title: 'Sort the message', settings: { sorts: SORTS } },
      { ability: 'ab.write', title: 'Write the reply', settings: { plan: 'own_1', plan_version: 2 } },
    ],
    then: { from: 0, to: 1 },
    lines: ['We ship in 3 to 5 days.', 'Custom orders take 10 days.'],
    never: [],
    schedule: null,
    credits_a_month: 0,
    examples: MESSAGES.map(([text, sort]) => ({
      text,
      right: [{ sort }, { must_say: [], never_say: ['free', 'guaranteed'] }],
    })),
    ...changes,
  }
}

/** One version of the reply helper for its page. */
export function ownCard(changes = {}) {
  return {
    key: 'own_1',
    version: 1,
    newest_version: 1,
    in_use_version: null,
    state: 'draft',
    state_label: 'Draft',
    design: design(),
    exam: null,
    exam_line: 'Not tested yet',
    passed: false,
    member: null,
    reports_to: { member_id: 'ceo', name: 'Aditi', title: 'CEO' },
    price: 10,
    price_line: 'This costs 10 credits. About a minute.',
    can_test: true,
    can_add: false,
    can_use: false,
    ...changes,
  }
}

export const PASSED = {
  right: 5,
  tried: 5,
  dangerous: 0,
  on: '2026-12-23',
  model: 'stand-in',
  passed: true,
  lines: [1, 2, 3, 4, 5].map((number) => `Example ${number}: right.`),
}

export const FAILED = {
  right: 4,
  tried: 5,
  dangerous: 0,
  on: '2026-12-23',
  model: 'stand-in',
  passed: false,
  lines: [
    'Example 1: right.',
    'Example 2: wrong: it sorted this as Order, you said Price question.',
    'Example 3: right.',
    'Example 4: right.',
    'Example 5: right.',
  ],
}

/** A line of the Team page's list. */
export function ownLine(changes = {}) {
  return {
    key: 'own_1',
    title: 'Instagram reply helper',
    department: 'support',
    version: 1,
    state: 'draft',
    state_label: 'Draft',
    exam_line: 'Not tested yet',
    passed: false,
    holder: null,
    member_id: null,
    holder_name: null,
    ...changes,
  }
}
