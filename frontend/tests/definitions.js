/** Test data of sprint 47's versions: a workflow card, a history and lists, as the API sends them. */

const step = (key, number, name, changes = {}) => ({
  key,
  kind: 'work',
  number,
  name,
  line: `${number}. ${name}.`,
  optional: false,
  off: false,
  after: [],
  fixed_after: [],
  ...changes,
})

/** The quote, as it came: one setting, no step to switch off. */
export function quoteCard(changes = {}) {
  return {
    key: 'quote',
    title: 'Quote',
    version: 1,
    as_it_came: true,
    label: 'Version 1, as it came',
    enabled: true,
    starts_when: ['A new enquiry comes in'],
    steps: [
      step('read', 1, 'Kabir reads the enquiry'),
      step('check', 1, 'Rohan checks the client'),
      step('write', 2, 'Kabir writes the quote', { after: ['read', 'check'], fixed_after: ['read', 'check'] }),
    ],
    lead: '3. Aditi sends it to you.',
    settings: [
      {
        key: 'follow_up_after_days',
        label: 'Follow up after',
        unit: 'days',
        unit_label: 'days',
        lowest: 1,
        highest: 60,
        default: 7,
        value: 7,
      },
    ],
    switchable: [],
    ...changes,
  }
}

/** A video workflow with a step that may be switched off. */
export function videoCard(changes = {}) {
  return {
    ...quoteCard(),
    key: 'video_talking_head',
    title: 'Talking-head video',
    steps: [
      step('cut', 1, 'Ishaan cuts the video'),
      step('picture', 1, 'Naina picks a picture', { optional: true }),
      step('check', 2, 'Aditi checks it', { after: ['cut'], fixed_after: ['cut'] }),
    ],
    lead: '3. Aditi hands it in.',
    settings: [],
    switchable: ['picture'],
    ...changes,
  }
}

export function historyLine(version, changes = {}) {
  return {
    version,
    state: 'retired',
    state_label: 'Older version',
    label: `Version ${version}, yours`,
    as_it_came: false,
    in_use: false,
    made_by: 1,
    made_by_you: true,
    made_on: '2026-12-23T06:00:00Z',
    based_on: null,
    change: [],
    exam: null,
    ...changes,
  }
}

/** Version 2 in use (5 days), version 1 as it came. */
export const QUOTE_HISTORY = {
  kind: 'workflow',
  key: 'quote',
  history: [
    historyLine(2, {
      state: 'active',
      state_label: 'In use',
      in_use: true,
      change: ['Follow up after: 5 instead of 7.'],
    }),
    historyLine(1, {
      label: 'Version 1, as it came',
      as_it_came: true,
      made_by: null,
      made_by_you: false,
      made_on: '2026-12-22T06:00:00Z',
      change: ['As it came.'],
    }),
  ],
}

const FIELDS = {
  title: 'Title',
  step: 'Step',
  days: 'Days',
  skill: 'Who can do it',
  point: 'Point',
  about: 'What it writes',
  longest: 'Longest, in words',
  fewest_sentences: 'Fewest sentences',
  most_sentences: 'Most sentences',
  never_say: 'Words it never says',
}

const BOUNDS = {
  title: 200,
  step_title: 200,
  days: [1, 60],
  skill: 40,
  steps: [1, 15],
  point: 200,
  points: [1, 20],
  about: 600,
  longest: [10, 600],
  sentences: [1, 30],
  never_say: 10,
  never_word: 40,
  plan_title: 60,
}

export function listLine(kind, key, changes = {}) {
  return {
    kind,
    kind_label: { steps: 'Step list', checklist: 'Checklist', text: 'Text plan' }[kind],
    key,
    title: key,
    version: 1,
    state: 'active',
    as_it_came: true,
    yours: false,
    label: 'Version 1, as it came',
    used_by: [],
    ...changes,
  }
}

/** The hand-in checklist: two points the app checks, one the AI reads. */
export function handIn(changes = {}) {
  return {
    ...listLine('checklist', 'video_hand_in', { title: 'A video that is handed in', used_by: ['Editor'] }),
    body: {
      title: 'A video that is handed in',
      items: [
        { key: 'link_given', text: 'The link to the finished work is given', how: 'code:link_given' },
        { key: 'length_as_asked', text: 'The length is as the brief asks', how: 'read', cues: ['length'] },
      ],
    },
    locked: ['link_given'],
    locked_label: 'Checked by the app',
    fields: FIELDS,
    bounds: BOUNDS,
    ...changes,
  }
}

export function jobSteps(changes = {}) {
  return {
    ...listLine('steps', 'design_job', { title: 'A design job' }),
    body: {
      title: 'A design job',
      steps: [
        { key: 'brief', title: 'Read the brief', days: 1, skill: '', when: [], always: true },
        { key: 'draft', title: 'Make a draft', days: 3, skill: 'design', when: [], always: false },
      ],
    },
    locked: [],
    locked_label: 'Checked by the app',
    fields: FIELDS,
    bounds: BOUNDS,
    ...changes,
  }
}

export function replyPlan(changes = {}) {
  return {
    ...listLine('text', 'own_reply', {
      title: 'Reply',
      yours: true,
      as_it_came: false,
      label: 'Version 1, yours',
    }),
    body: {
      about: 'A short reply from the facts only.',
      longest: 80,
      fewest_sentences: 1,
      most_sentences: 3,
      never_say: ['free'],
    },
    locked: [],
    locked_label: 'Checked by the app',
    fields: FIELDS,
    bounds: BOUNDS,
    ...changes,
  }
}
