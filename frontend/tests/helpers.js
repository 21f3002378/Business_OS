/** Shared test data and helpers. */

/**
 * @param {number} status
 * @param {unknown} [body] sent as JSON; leave out for an empty body
 */
export function jsonResponse(status, body) {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function clearCookies() {
  for (const part of document.cookie.split(';')) {
    const name = part.split('=')[0].trim()
    if (name) document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`
  }
}

export const ME = {
  user: { id: 1, email: 'owner@example.com' },
  memberships: [
    {
      company_id: 'c-sample',
      company_name: 'Sitara Candles (sample)',
      role: 'owner',
      is_sample: true,
      packs: ['inventory'],
    },
    {
      company_id: 'c-real',
      company_name: 'Asha Home Services',
      role: 'staff',
      is_sample: false,
      packs: [],
    },
  ],
}

/** A small org: the CEO, two reports, and a member whose manager is missing. */
export const ORG_GRAPH = {
  company_id: 'c-sample',
  departments: [
    { id: 'd-lead', key: 'leadership', name: 'Leadership', parent_id: null, sort_order: 0 },
    { id: 'd-inv', key: 'inventory', name: 'Inventory', parent_id: 'd-lead', sort_order: 1 },
    { id: 'd-prod', key: 'production', name: 'Production', parent_id: 'd-lead', sort_order: 2 },
  ],
  members: [
    member('ceo', 'Aditi', 'CEO', 'ai', 'd-lead', null),
    member('isha', 'Isha', 'Inventory Manager', 'ai', 'd-inv', 'ceo'),
    member('ravi', 'Ravi', 'Production Lead', 'human', 'd-prod', 'ceo'),
  ],
  edges: [
    { source: 'ceo', target: 'isha', kind: 'reports_to' },
    { source: 'ceo', target: 'ravi', kind: 'reports_to' },
  ],
}

/**
 * @param {string} id
 * @param {string} name
 * @param {string} title
 * @param {'ai' | 'human'} kind
 * @param {string | null} departmentId
 * @param {string | null} reportsToId
 */
export function member(id, name, title, kind, departmentId, reportsToId) {
  return {
    id,
    kind,
    role_key: id,
    display_name: name,
    title,
    department_id: departmentId,
    reports_to_id: reportsToId,
    status: 'active',
  }
}

/** A task of Isha's in the sample company. */
export function makeTask(changes = {}) {
  return {
    id: 't1',
    type: 'inv.stock_report',
    title: 'Stock report',
    status: 'done',
    status_reason: null,
    headline: 'Soy wax lasts 6 days.',
    because: null,
    member_id: 'isha',
    contact_id: 'ceo',
    created_at: '2026-12-13T04:00:00Z',
    updated_at: '2026-12-13T04:00:30Z',
    next_attempt_at: null,
    ...changes,
  }
}

export const REPORT = {
  day: '2026-12-13',
  headline: 'Soy wax lasts 6 days.',
  to_reorder: [
    {
      item_id: 'wax',
      name: 'Soy wax',
      unit: 'kg',
      on_hand: '18.25',
      days_left: 6,
      reorder_days: 14,
      on_order: '50',
      expected_on: '2026-12-16',
      why: 'It stops the rose candle first.',
    },
  ],
  enough: [
    {
      item_id: 'jar',
      name: 'Glass jar',
      unit: 'pcs',
      on_hand: '400',
      days_left: null,
      reorder_days: 14,
      on_order: null,
      expected_on: null,
    },
  ],
  can_make: [
    { item_id: 'rose', name: 'Rose candle', unit: 'pcs', quantity: 1101, limited_by: ['Soy wax', 'Lid'] },
  ],
  production: 'Rose candle stops first.',
  words_by: 'model',
}

export const RUN = {
  attempt: 1,
  status: 'done',
  started_at: '2026-12-13T04:00:00Z',
  finished_at: '2026-12-13T04:00:30Z',
  error: null,
  tokens_in: 5000,
  tokens_out: 706,
  cost_micros: 9600,
  steps: [
    step(1, 'code', 'Calculated the stock'),
    step(2, 'model', 'Asked the AI model', { model: 'some-model', latency_ms: 4200 }),
    step(3, 'model', 'Asked the AI model', { model: 'busy-model', error: 'Transient: 503' }),
    step(4, 'code', 'Compared the answer with the records', { problems: ['the number 9 is wrong.'] }),
  ],
}

function step(seq, kind, label, changes = {}) {
  return { seq, kind, label, error: null, problems: [], model: null, latency_ms: 10, ...changes }
}

/** The CEO's request of two orders, as the API sends it. */
export function makeApproval(changes = {}, card = {}) {
  return {
    id: 'a1',
    task_id: 'r1',
    requested_by_id: 'ceo',
    round: 1,
    status: 'pending',
    summary: 'I recommend ordering wax and jars for ₹404.50.',
    amount_minor: 40450,
    created_at: '2026-12-13T04:05:00Z',
    expires_at: '2026-12-20T04:05:00Z',
    decided_at: null,
    reason: null,
    outcome: null,
    ...changes,
    card: {
      currency: 'INR',
      reasons: 'Soy wax runs out first.',
      orders: [
        {
          supplier_id: 's1',
          supplier_name: 'Deccan Wax',
          arrives_on: '2026-12-18',
          total_minor: 30050,
          why: 'The cheapest in time.',
          lines: [purchaseLine('wax', 'Soy wax', 'kg', '12.5', 2404, 30050)],
        },
        {
          supplier_id: 's2',
          supplier_name: 'Glass House',
          arrives_on: '2026-12-20',
          total_minor: 10400,
          why: 'The only supplier.',
          lines: [purchaseLine('jar', 'Glass jar', 'pcs', '104', 100, 10400)],
        },
      ],
      money: {
        cash_minor: 100000,
        held_minor: 20000,
        promised_minor: 0,
        purchase_minor: 40450,
        left_minor: 39550,
        usual_month_minor: 30000,
        verdict: 'enough',
      },
      warnings: [],
      over_limit: [],
      colleagues: [
        {
          task_id: 't1',
          member_id: 'isha',
          name: 'Isha',
          title: 'Inventory Manager',
          says: 'Soy wax lasts 6 days.',
        },
      ],
      ...card,
    },
  }
}

function purchaseLine(id, name, unit, quantity, price, total) {
  return { item_id: id, name, unit, quantity, price_minor: price, total_minor: total }
}
