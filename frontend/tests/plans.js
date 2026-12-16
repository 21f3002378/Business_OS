/** A described pottery, as the API sends it. */

const department = (key, name, changes = {}) => ({
  key,
  name,
  reason: `Because of ${key}.`,
  quoted: false,
  included: true,
  always: false,
  without: null,
  limits: [],
  ...changes,
})

const LICENCE = { key: 'licence', title: 'Licence', text: 'Only you sign.' }

export const PROPOSAL = {
  company_name: null,
  lines: [
    { key: 'makes', label: 'Makes and sells: clay pots' },
    { key: 'classes', label: 'Teaches: pottery classes' },
  ],
  departments: [
    department('sales', 'Sales', { without: 'Nobody looks after customers.' }),
    department('marketing', 'Marketing', { included: false }),
    department('inventory', 'Inventory', { quoted: true, reason: 'we keep wet clay' }),
    department('procurement', 'Procurement', { without: 'Nobody prepares restocks.' }),
    department('service', 'Classes'),
    department('finance', 'Finance', { always: true }),
    department('compliance', 'Licences and Rules', { included: false, limits: [LICENCE] }),
  ],
  members: [
    {
      key: 'ceo',
      name: 'Aditi',
      title: 'CEO',
      department: 'leadership',
      must: true,
      stops_without: [],
      jobs: [
        { needs: ['inventory', 'procurement'], work: ['Morning brief', 'Restock decision'] },
        { needs: [], work: ['Morning brief'] },
      ],
    },
    {
      key: 'procurement_manager',
      name: 'Neha',
      title: 'Procurement Manager',
      department: 'procurement',
      must: false,
      stops_without: ['Restock'],
      jobs: [{ needs: ['inventory', 'procurement'], work: ['Restock plan'] }],
    },
  ],
  people: [{ name: null, job: 'Helper', department: 'service' }],
  limits: [{ key: 'children', title: 'Children', text: 'Only you decide.' }],
  outside: ['Instagram'],
  planned: false,
}

/** @param {object} [changes] */
export function makePlan(changes = {}) {
  return {
    company_id: 'c-draft',
    head_name: 'Aditi',
    state: 'reading',
    description: 'We make clay pots and teach pottery to children.',
    is_sample: true,
    by_hand: false,
    ai_may_read: true,
    problem: null,
    questions: [],
    proposal: null,
    ...changes,
  }
}

export const QUESTIONS = [
  { key: 'department:delivery', group: 'department', text: 'Do you bring things?', answer: null },
  { key: 'limit:children', group: 'limit', text: 'Do children come to you?', answer: null },
]

export const COMPANY = {
  id: 'c-draft',
  name: 'Meera’s Pottery',
  role: 'owner',
  is_sample: true,
  packs: ['inventory'],
}
