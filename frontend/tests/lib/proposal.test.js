import { describe, expect, it } from 'vitest'

import { previewOf, startEdit, toCreate } from '@/lib/proposal.js'

import { PROPOSAL } from '../plans.js'

const without = (key) => {
  const edit = startEdit(PROPOSAL)
  edit.departments = edit.departments.filter((each) => each !== key)
  return edit
}

describe('the proposal while it is changed', () => {
  it('starts as it was proposed', () => {
    const edit = startEdit(PROPOSAL)
    const preview = previewOf(PROPOSAL, edit)

    expect(edit.departments).toEqual(['sales', 'inventory', 'procurement', 'service', 'finance'])
    expect(preview.employees.map((each) => each.name)).toEqual(['Aditi', 'Neha'])
    expect(preview.employees[0].work).toContain('Restock decision')
    expect(preview.consequences).toEqual([])
    expect(preview.notCreated).toEqual([])
    expect(preview.withoutAi.map((each) => each.name)).toContain('Classes')
  })

  it('says what is missing without a department, and who is not created', () => {
    const preview = previewOf(PROPOSAL, without('procurement'))

    expect(preview.consequences).toEqual([
      { key: 'procurement', name: 'Procurement', text: 'Nobody prepares restocks.' },
    ])
    expect(preview.employees.map((each) => each.name)).toEqual(['Aditi'])
    expect(preview.employees[0].work).toEqual(['Morning brief'])
    expect(preview.notCreated.map((each) => each.name)).toEqual(['Neha'])
  })

  it('shows a limit that comes with a department', () => {
    const edit = startEdit(PROPOSAL)
    edit.departments.push('compliance')

    expect(previewOf(PROPOSAL, edit).limits.map((each) => each.key)).toEqual([
      'children',
      'licence',
    ])
  })

  it('sends only what is on the screen', () => {
    const edit = without('service')
    edit.company_name = '  Meera’s Pottery '
    edit.names.ceo = ' Kavya '
    edit.names.procurement_manager = '  '

    expect(toCreate(PROPOSAL, edit)).toEqual({
      company_name: 'Meera’s Pottery',
      departments: ['sales', 'inventory', 'procurement', 'finance'],
      names: { ceo: 'Kavya', procurement_manager: 'Neha' },
      // The department of this person was taken away
      people: [{ name: null, job: 'Helper', department: null }],
    })
  })
})
