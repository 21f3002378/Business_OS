import { useUrlSelection } from '@/composables/useUrlSelection.js'

/** The employee whose profile is open (?member=<id>). */
export function useSelectedMember() {
  const { selectedId, open, close } = useUrlSelection('member')
  return { selectedMemberId: selectedId, openMember: open, closeMember: close }
}
