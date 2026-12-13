/** Plain-language labels for values the API returns as codes. */

const MEMBER_STATUS = {
  draft: 'Draft',
  probation: 'On probation',
  active: 'Active',
  paused: 'Paused',
  retired: 'Retired',
  invited: 'Invited',
}

/**
 * @param {string} status
 * @returns {string}
 */
export function memberStatusLabel(status) {
  return MEMBER_STATUS[status] ?? status
}

const LEDGER_KIND = {
  income: 'Money in',
  expense: 'Money out',
  receivable: 'Customer owes you',
  commitment: 'Promised to supplier',
  advance_earned: 'Advance earned',
}

/** The kinds of ledger entry, for a filter. */
export const ledgerKindOptions = Object.entries(LEDGER_KIND).map(([value, label]) => ({
  value,
  label,
}))

/**
 * @param {string} kind
 * @returns {string}
 */
export function ledgerKindLabel(kind) {
  return LEDGER_KIND[kind] ?? kind
}

/**
 * Why stock changed. Production uses up materials and makes products.
 * @param {{ reason: string, quantity: string }} movement
 * @returns {string}
 */
export function movementLabel({ reason, quantity }) {
  if (reason === 'production') {
    return quantity.startsWith('-') ? 'Used in production' : 'Made'
  }
  const labels = { sale: 'Sold', purchase: 'Received from supplier', adjustment: 'Stock corrected' }
  return labels[reason] ?? reason
}

/**
 * @param {'ai' | 'human'} kind
 * @returns {string}
 */
export function memberKindLabel(kind) {
  return kind === 'ai' ? 'AI' : 'Human'
}

const RULE = {
  ask: 'Ask me',
  report: 'Do it and tell me',
  allow: 'Do it',
  refuse: 'Never do it',
}

/** What the owner can choose for one kind of change. */
export const ruleOptions = Object.entries(RULE).map(([value, label]) => ({ value, label }))

/**
 * @param {string} rule
 * @returns {string}
 */
export function ruleLabel(rule) {
  return RULE[rule] ?? rule
}
