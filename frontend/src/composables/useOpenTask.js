import { useRoute, useRouter } from 'vue-router'

import { useUrlSelection } from '@/composables/useUrlSelection.js'

/** The task whose drawer is open (?task=<id>), on any page. */
export function useOpenTask() {
  const route = useRoute()
  const router = useRouter()
  const { selectedId, close } = useUrlSelection('task')

  /**
   * One drawer at a time: a profile makes room, and the back button returns to it.
   * @param {string} id
   */
  function open(id) {
    const query = { ...route.query, task: id }
    delete query.member
    router.push({ query })
  }

  return { openTaskId: selectedId, openTask: open, closeTask: close }
}
