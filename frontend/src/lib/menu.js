/** The pages in the menu. The bar at the top and the one at the bottom read this list. */

/**
 * @typedef {object} MenuEntry
 * @property {string} name the name of the route
 * @property {string} label
 * @property {string} icon a drawing of AppIcon.vue
 */

/**
 * @param {ReturnType<typeof import('@/stores/session.js').useSessionStore>} session
 * @returns {MenuEntry[]}
 */
export function menuOf(session) {
  return [
    { name: 'home', label: 'Home', icon: 'home' },
    { name: 'office', label: 'Office', icon: 'office' },
    session.isOwner && { name: 'money', label: 'Money', icon: 'money' },
    session.hasPack('inventory') && { name: 'stock', label: 'Stock', icon: 'stock' },
    session.isOwner &&
      session.hasPack('client_work') && { name: 'clients', label: 'Clients', icon: 'clients' },
    session.isOwner && { name: 'control', label: 'Control', icon: 'control' },
  ].filter(Boolean)
}

/** On a phone the pages needed most stay in the bar; the others stand behind "Menu". */
const IN_THE_BAR = ['home', 'office', 'money']

/**
 * @param {MenuEntry[]} entries
 * @returns {{ bar: MenuEntry[], rest: MenuEntry[] }}
 */
export function forPhone(entries) {
  const bar = entries.filter(({ name }) => IN_THE_BAR.includes(name))
  // Staff have no money page; their stock is the next most needed
  if (bar.length < 3) bar.push(...entries.filter(({ name }) => name === 'stock'))
  return { bar, rest: entries.filter((entry) => !bar.includes(entry)) }
}
