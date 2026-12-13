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
