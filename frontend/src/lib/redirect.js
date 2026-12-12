/**
 * Where to go after logging in. Only paths inside this app are allowed, so a
 * crafted link cannot send the owner to another site.
 *
 * @param {unknown} value the `redirect` query parameter
 * @returns {string}
 */
export function safeRedirect(value) {
  if (typeof value !== 'string') return '/'
  if (!value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) return '/'
  return value
}
