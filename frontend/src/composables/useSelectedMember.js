import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

/**
 * The employee whose profile is open, kept in the URL (?member=<id>) so the
 * back button closes the profile and a link can open it directly.
 */
export function useSelectedMember() {
  const route = useRoute()
  const router = useRouter()

  const selectedMemberId = computed(() =>
    typeof route.query.member === 'string' ? route.query.member : null,
  )

  /** @param {string} memberId */
  function openMember(memberId) {
    router.push({ query: { ...route.query, member: memberId } })
  }

  function closeMember() {
    const query = { ...route.query }
    delete query.member
    router.push({ query })
  }

  return { selectedMemberId, openMember, closeMember }
}
