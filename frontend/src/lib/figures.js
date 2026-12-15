/**
 * The figures. An AI employee is a small round robot, so nobody takes Rohan for a real person.
 * Real people have skin, hair and clothes. Both are drawn here, without photos (decision D98).
 */

const SHIRTS = ['#1f7a5c', '#3f7fb5', '#d9773f', '#5a9e6f', '#7a68ac', '#c2587a', '#4d8f93', '#b98a2f']
const SKINS = ['#8d5a3b', '#b97f55', '#a06a45', '#cf9a6f']
const HAIR = ['#2a1d17', '#3b2a20', '#1d1a1a']
const EXTRAS = ['star', 'phones', 'cap', 'tie', 'glasses', 'none', 'tie', 'phones']

/**
 * The same person always looks the same.
 * @param {{ kind: string, reports_to_id: string | null }} member
 * @param {number} index their place in the team
 */
export function lookOf(member, index) {
  const head = !member.reports_to_id && member.kind === 'ai'
  return {
    kind: member.kind,
    shirt: SHIRTS[index % SHIRTS.length],
    extra: head ? 'star' : EXTRAS[(index % (EXTRAS.length - 1)) + 1],
    skin: SKINS[index % SKINS.length],
    hair: HAIR[index % HAIR.length],
  }
}

export function darker(colour, by) {
  const [r, g, b] = [1, 3, 5].map((at) => parseInt(colour.slice(at, at + 2), 16))
  const to = by < 0 ? 0 : 255
  const mix = (each) => Math.round(each + (to - each) * Math.abs(by))
  return `#${[r, g, b].map((each) => mix(each).toString(16).padStart(2, '0')).join('')}`
}

/** 0,0 is the floor under the figure. It is about 72 high. */
export function figure(look) {
  return look.kind === 'ai' ? robot(look) : person(look)
}

function robot({ shirt, extra }) {
  const shadow = darker(shirt, -0.2)
  const extras = {
    star: `<path d="M0 -87l2.6 5.2 5.8.8-4.2 4 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4 5.8-.8z" fill="#f5b83d"/>`,
    phones: `<path d="M-14.5 -58a14.5 15.5 0 0 1 29 0" fill="none" stroke="${shadow}" stroke-width="3"/>
      <rect x="-18" y="-61" width="6" height="11" rx="3" fill="${shirt}"/>
      <rect x="12" y="-61" width="6" height="11" rx="3" fill="${shadow}"/>`,
    cap: `<path d="M-13.5 -62q0 -11 13.5 -11t13.5 11z" fill="${shirt}"/>
      <path d="M-13.5 -62h-7q1 -4 8 -4z" fill="${shadow}"/>`,
    tie: `<path d="M-3 -41h6l-1.6 4 2.6 10-4 4-4-4 2.6-10z" fill="#f4f7f4"/>`,
    glasses: `<g fill="none" stroke="#f5b83d" stroke-width="1.7"><circle cx="-5.5" cy="-56" r="5.2"/>
      <circle cx="5.5" cy="-56" r="5.2"/></g>`,
    none: '',
  }
  const inFront = ['tie', 'glasses'].includes(extra)
  return `
    <path d="M-16 -8v-18q0 -16 16 -16t16 16v18z" fill="${shirt}"/>
    <path d="M4 -41.5q12 2.5 12 15.5v18h-9q4 -18 -3 -33.5z" fill="${shadow}"/>
    <path d="M-14 -30q-7 8 -1 17M14 -30q7 8 1 17" fill="none" stroke="${shadow}" stroke-width="6" stroke-linecap="round"/>
    ${inFront ? '' : extras[extra]}
    ${extra === 'star' || extra === 'cap' ? '' : '<path d="M0 -70v-7" stroke="#b9c7bf" stroke-width="2"/><circle class="beacon" cy="-79" r="3"/>'}
    <rect x="-14.5" y="-70" width="29" height="26" rx="10.5" fill="#fbfdfb"/>
    <path d="M6 -70h-2q6 13 0 26h0q10.500 0 10.500 -10.500v-5q0 -10.500 -8.500 -10.500z" fill="#dfe9e2"/>
    <rect x="-10.500" y="-63" width="21" height="13.500" rx="6.700" fill="#16362b"/>
    <g class="eyes" fill="#8df3c5"><circle cx="-4.800" cy="-56.300" r="2.300"/><circle cx="4.800" cy="-56.300" r="2.300"/></g>
    ${inFront ? extras[extra] : ''}`
}

function person({ shirt, skin, hair }) {
  const shadow = darker(shirt, -0.18)
  return `
    <path d="M-16 -8v-19q0 -14 16 -14t16 14v19z" fill="${shirt}"/>
    <path d="M4 -40.700q12 2 12 13.700v19h-9q4 -17 -3 -32.700z" fill="${shadow}"/>
    <path d="M-9 -8v-22h18v22z" fill="#f2e3c6"/><path d="M-9 -30l2 -9M9 -30l-2 -9" stroke="#f2e3c6" stroke-width="2.500"/>
    <path d="M-14 -29q-7 8 -1 17M14 -29q7 8 1 17" fill="none" stroke="${skin}" stroke-width="5.500" stroke-linecap="round"/>
    <rect x="-4.500" y="-46" width="9" height="8" rx="3" fill="${darker(skin, -0.18)}"/>
    <circle cy="-56" r="12.500" fill="${skin}"/>
    <path d="M-13 -55q-2 -16 13 -16t13 16q-2 -7 -7 -9q-9 3 -15 1q-3 3 -4 8z" fill="${hair}"/>
    <g fill="#2a1d17"><circle cx="-4.500" cy="-54.500" r="1.500"/><circle cx="4.500" cy="-54.500" r="1.500"/></g>
    <path d="M-4 -49.500q4 3.200 8 0" fill="none" stroke="#2a1d17" stroke-width="1.400" stroke-linecap="round"/>`
}

/** Only the head, for lists, cards and the flat map. */
export function portrait(look, size = 44) {
  const ground = look.kind === 'ai' ? darker(look.shirt, 0.78) : '#f4e6d3'
  return `<svg class="portrait" viewBox="-24 -90 48 48" width="${size}" height="${size}" aria-hidden="true">
    <defs><clipPath id="round-head"><circle cy="-66" r="24"/></clipPath></defs>
    <circle cy="-66" r="24" fill="${ground}"/><g clip-path="url(#round-head)"><g transform="translate(0 -6)">${figure(look)}</g></g></svg>`
}
