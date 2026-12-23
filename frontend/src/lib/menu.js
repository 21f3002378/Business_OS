import { translate } from '@/lib/i18n.js'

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
  const entries = [
    { name: 'home', label: 'Home', icon: 'home' },
    { name: 'office', label: 'Office', icon: 'office' },
    { name: 'chat', label: 'Chat', icon: 'talk' },
    !session.isOwner && { name: 'my-work', label: 'My work', icon: 'work' },
    session.isOwner && { name: 'money', label: 'Money', icon: 'money' },
    session.hasPack('inventory') && { name: 'stock', label: 'Stock', icon: 'stock' },
    session.isOwner &&
      session.hasPack('client_work') && { name: 'clients', label: 'Clients', icon: 'clients' },
    session.isOwner &&
      session.hasPack('social') && { name: 'social', label: 'Posts', icon: 'social' },
    session.isOwner && { name: 'control', label: 'Control', icon: 'control' },
  ].filter(Boolean)
  const language = session.user?.language
  return entries.map((entry) => ({ ...entry, label: translate(language, `menu.${entry.name}`) }))
}

/**
 * Whether the page on screen is this entry or one of its parts. The router's own mark does not
 * do: to it, Home is part of every page, because every page stands in the same frame.
 *
 * @param {import('vue-router').RouteLocationNormalizedLoaded} route
 * @param {string} name
 */
export const isHere = (route, name) =>
  route.meta.under === name || route.matched.some((record) => record.name === name)

/** On a phone the pages needed most stay in the bar; the others stand behind "Menu". */
const IN_THE_BAR = ['home', 'office', 'money', 'my-work']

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
