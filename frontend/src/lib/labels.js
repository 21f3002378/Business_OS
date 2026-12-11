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

/**
 * @param {'ai' | 'human'} kind
 * @returns {string}
 */
export function memberKindLabel(kind) {
  return kind === 'ai' ? 'AI' : 'Human'
}
