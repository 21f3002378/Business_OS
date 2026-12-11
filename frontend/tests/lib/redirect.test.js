import { describe, expect, it } from 'vitest'

import { safeRedirect } from '@/lib/redirect.js'

describe('safeRedirect', () => {
  it('keeps paths inside the app', () => {
    expect(safeRedirect('/company?member=1')).toBe('/company?member=1')
  })

  it.each([
    ['another site', 'https://example.com/'],
    ['a protocol-relative link', '//example.com'],
    ['a backslash trick', '/\\example.com'],
    ['a relative path', 'company'],
    ['a missing value', undefined],
    ['a repeated parameter', ['/a', '/b']],
  ])('sends %s to the overview', (_, value) => {
    expect(safeRedirect(value)).toBe('/')
  })
})
