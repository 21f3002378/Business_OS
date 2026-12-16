/**
 * The proposed company while the owner changes it. The server checks all of it again.
 *
 * @typedef {import('@/api/builder.js').Proposal} Proposal
 *
 * @typedef {object} Edit what the owner decides
 * @property {string} company_name
 * @property {string[]} departments keys of the departments that stay
 * @property {Record<string, string>} names of the AI employees
 * @property {import('@/api/builder.js').Person[]} people
 * @property {Record<string, 'ai' | 'person' | 'none'>} posts who holds each post
 * @property {Record<string, string>} post_people the name of the person, by post
 * @property {boolean | null} ai_reads the answer to "may the AI read this company"
 */

/**
 * @param {Proposal} proposal
 * @returns {Edit}
 */
export function startEdit(proposal) {
  return {
    company_name: proposal.company_name ?? '',
    departments: proposal.departments.filter((each) => each.included).map((each) => each.key),
    names: Object.fromEntries(proposal.members.map((member) => [member.key, member.name])),
    people: proposal.people.map((person) => ({ ...person })),
    posts: Object.fromEntries(
      proposal.members.map((member) => [member.key, member.person_only ? 'none' : 'ai']),
    ),
    post_people: {},
    ai_reads: null,
  }
}

/**
 * What the company looks like with these changes.
 * @param {Proposal} proposal
 * @param {Edit} edit
 */
export function previewOf(proposal, edit) {
  const kept = new Set(edit.departments)
  const holding = (member) => edit.posts?.[member.key] ?? (member.person_only ? 'none' : 'ai')
  const posts = proposal.members.flatMap((member) => {
    const job = member.jobs.find((each) => each.needs.every((key) => kept.has(key)))
    return job ? [{ ...member, work: job.work, holder: holding(member) }] : []
  })
  const employees = posts.filter((member) => member.holder === 'ai')
  const staffed = new Set(employees.map((member) => member.department))
  const there = new Set(proposal.limits.map((limit) => limit.key))
  const brought = proposal.departments
    .filter((each) => kept.has(each.key))
    .flatMap((each) => each.limits)
    .filter((limit) => !there.has(limit.key))
  return {
    employees,
    /** Every post that can be filled, whoever holds it */
    posts,
    /** Who was proposed and is not created now */
    notCreated: proposal.members.filter(
      (member) =>
        !posts.some((each) => each.key === member.key) &&
        proposal.departments.some((each) => each.key === member.department && each.included),
    ),
    /** Departments where no AI employee can do anything yet */
    withoutAi: proposal.departments.filter((each) => kept.has(each.key) && !staffed.has(each.key)),
    consequences: proposal.departments
      .filter((each) => each.included && !kept.has(each.key) && each.without)
      .map((each) => ({ key: each.key, name: each.name, text: each.without })),
    limits: [...proposal.limits, ...brought],
  }
}

/**
 * Exactly what is on the screen, as the server wants it.
 * @param {Proposal} proposal
 * @param {Edit} edit
 */
export function toCreate(proposal, edit) {
  const { employees, posts } = previewOf(proposal, edit)
  const apart = posts.filter((member) => member.holder !== 'ai')
  return {
    company_name: edit.company_name.trim(),
    departments: edit.departments,
    names: Object.fromEntries(
      employees.map((member) => [member.key, edit.names[member.key].trim() || member.name]),
    ),
    posts: Object.fromEntries(apart.map((member) => [member.key, member.holder])),
    post_people: Object.fromEntries(
      apart
        .filter((member) => member.holder === 'person' && edit.post_people?.[member.key]?.trim())
        .map((member) => [member.key, edit.post_people[member.key].trim()]),
    ),
    ai_reads: edit.ai_reads ?? null,
    people: edit.people.map((person) => ({
      name: person.name?.trim() || null,
      job: person.job.trim(),
      department: edit.departments.includes(person.department ?? '') ? person.department : null,
    })),
  }
}
