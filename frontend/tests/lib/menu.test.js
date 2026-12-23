import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { forPhone, menuOf } from '@/lib/menu.js'
import { useSessionStore } from '@/stores/session.js'

import { ME } from '../helpers.js'

let session

beforeEach(() => {
  setActivePinia(createPinia())
  session = useSessionStore()
  session.user = ME.user
})

const names = () => menuOf(session).map((entry) => entry.name)

describe('the Posts entry (S46-11)', () => {
  it('is in the menu of an owner whose company has the social team', () => {
    session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
    expect(names()).toContain('social')
    expect(menuOf(session).find((entry) => entry.name === 'social').label).toBe('Posts')
  })

  it('is behind "Menu" on a phone, not in the bar', () => {
    session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
    const { bar, rest } = forPhone(menuOf(session))
    expect(bar.map((entry) => entry.name)).not.toContain('social')
    expect(rest.map((entry) => entry.name)).toContain('social')
  })

  it('is never shown to staff, and not without the social team', () => {
    session.memberships = [{ ...ME.memberships[0], role: 'staff', packs: ['social'] }]
    expect(names()).not.toContain('social')
    session.memberships = [{ ...ME.memberships[0], packs: ['inventory'] }]
    expect(names()).not.toContain('social')
  })

  it('is in Hindi for a Hindi login', () => {
    session.user = { ...ME.user, language: 'hi' }
    session.memberships = [{ ...ME.memberships[0], packs: ['social'] }]
    expect(menuOf(session).find((entry) => entry.name === 'social').label).toBe('पोस्ट')
  })
})
