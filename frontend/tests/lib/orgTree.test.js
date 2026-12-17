import { describe, expect, it } from 'vitest'

import { buildOrgTree, countNodes } from '@/lib/orgTree.js'

import { member, ORG_GRAPH } from '../helpers.js'

/** @param {import('@/lib/orgTree.js').OrgNode[]} nodes */
function names(nodes) {
  return nodes.map((node) => node.member.display_name)
}

/** @param {object[]} members */
function graphOf(members) {
  return { company_id: 'c', departments: [], members, edges: [] }
}

describe('buildOrgTree', () => {
  it('puts the CEO on top with their reports below, in the API order', () => {
    const roots = buildOrgTree(ORG_GRAPH)

    expect(names(roots)).toEqual(['Aditi'])
    expect(names(roots[0].children)).toEqual(['Isha', 'Ravi'])
    expect(roots[0].children[1].children).toEqual([])
  })

  it("attaches each member's department", () => {
    const [ceo] = buildOrgTree(ORG_GRAPH)

    expect(ceo.department?.name).toBe('Leadership')
    expect(ceo.children.map((node) => node.department?.name)).toEqual(['Inventory', 'Production'])
  })

  it('shows a member whose manager is missing at the top', () => {
    const roots = buildOrgTree(
      graphOf([member('a', 'A', 'CEO', 'ai', null, null), member('b', 'B', 'X', 'ai', null, 'gone')]),
    )

    expect(names(roots)).toEqual(['A', 'B'])
    expect(roots[0].department).toBeNull()
  })

  it('shows a member who reports to themselves at the top', () => {
    const roots = buildOrgTree(graphOf([member('a', 'A', 'CEO', 'ai', null, 'a')]))

    expect(names(roots)).toEqual(['A'])
    expect(roots[0].children).toEqual([])
  })

  it('never loses anyone or loops forever on a reporting cycle', () => {
    const roots = buildOrgTree(
      graphOf([
        member('ceo', 'CEO', 'CEO', 'ai', null, null),
        member('a', 'A', 'X', 'ai', null, 'b'),
        member('b', 'B', 'X', 'ai', null, 'a'),
        member('c', 'C', 'X', 'ai', null, 'a'),
      ]),
    )

    expect(countNodes(roots)).toBe(4)
    const seen = []
    const walk = (nodes) =>
      nodes.forEach((node) => {
        seen.push(node.member.id)
        walk(node.children)
      })
    walk(roots)
    expect(seen.sort()).toEqual(['a', 'b', 'c', 'ceo'])
  })

  it('returns no roots for an empty company', () => {
    expect(buildOrgTree(graphOf([]))).toEqual([])
  })
})

describe('countNodes', () => {
  it('counts every member in the tree', () => {
    expect(countNodes(buildOrgTree(ORG_GRAPH))).toBe(3)
  })
})

describe('a person without a boss', () => {
  const ceo = { ...member('ceo', 'Aditi', 'CEO', 'ai', 'lead', null), owner_contact: true }
  const lead = member('lead1', 'Isha', 'Sales', 'ai', 'sales', 'ceo')

  it('is drawn under the top member of their department', () => {
    const asha = member('p1', 'Asha', 'Seller', 'human', 'sales', null)
    const roots = buildOrgTree(graphOf([ceo, lead, asha]))
    expect(names(roots)).toEqual(['Aditi'])
    expect(names(roots[0].children[0].children)).toEqual(['Asha'])
  })

  it('is drawn under the head when the department has nobody else', () => {
    const asha = member('p1', 'Asha', 'Seller', 'human', 'hr', null)
    const roots = buildOrgTree(graphOf([ceo, asha]))
    expect(names(roots)).toEqual(['Aditi'])
    expect(names(roots[0].children)).toEqual(['Asha'])
  })
})
