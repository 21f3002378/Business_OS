/**
 * Turns the flat org graph from the API into a tree for drawing.
 *
 * @typedef {import('../api/companies.js').OrgGraph} OrgGraph
 * @typedef {import('../api/companies.js').OrgMember} OrgMember
 * @typedef {import('../api/companies.js').OrgDepartment} OrgDepartment
 *
 * @typedef {object} OrgNode
 * @property {OrgMember} member
 * @property {OrgDepartment | null} department
 * @property {OrgNode[]} children
 */

/**
 * Members keep the API's order. A member whose manager is missing becomes a root,
 * and broken data (a reporting cycle) never hides anyone or loops forever.
 *
 * @param {OrgGraph} graph
 * @returns {OrgNode[]} the top of the org, usually just the CEO
 */
export function buildOrgTree(graph) {
  const departments = new Map(graph.departments.map((d) => [d.id, d]))
  /** @type {Map<string, OrgNode>} */
  const nodes = new Map(
    graph.members.map((member) => [
      member.id,
      { member, department: departments.get(member.department_id) ?? null, children: [] },
    ]),
  )

  /** @type {OrgNode[]} */
  const roots = []
  for (const node of nodes.values()) {
    const manager = nodes.get(node.member.reports_to_id)
    if (manager && manager !== node) {
      manager.children.push(node)
    } else {
      roots.push(node)
    }
  }

  // Members caught in a reporting cycle are unreachable from any root:
  // detach each from its manager and show it at the top instead.
  const reached = new Set()
  const visit = (node) => {
    if (reached.has(node)) return
    reached.add(node)
    node.children.forEach(visit)
  }
  roots.forEach(visit)
  for (const node of nodes.values()) {
    if (reached.has(node)) continue
    const manager = nodes.get(node.member.reports_to_id)
    if (manager) manager.children = manager.children.filter((child) => child !== node)
    roots.push(node)
    visit(node)
  }
  return roots
}

/**
 * @param {OrgNode[]} roots
 * @returns {number} how many members the tree shows
 */
export function countNodes(roots) {
  return roots.reduce((total, node) => total + 1 + countNodes(node.children), 0)
}
