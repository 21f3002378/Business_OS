/** Tasks: two lists on the home screen, one on a profile, and the task that is open. */

import { defineStore } from 'pinia'

import { listTold, listWaitingApprovals } from '@/api/approvals.js'
import { getTask, listTasks } from '@/api/tasks.js'
import { remoteList, remoteRecord } from '@/lib/remote.js'

export const useTodayStore = defineStore('tasksToday', () => remoteList(listTasks))
export const useNeedsYouStore = defineStore('tasksNeedYou', () => remoteList(listTasks))
/** Done without asking, and not seen by the owner yet. */
export const useToldStore = defineStore('told', () => remoteRecord(listTold))

export const useWaitingApprovalsStore = defineStore('waitingApprovals', () =>
  remoteRecord(listWaitingApprovals),
)
export const useMemberTasksStore = defineStore('memberTasks', () => remoteList(listTasks))
export const useOpenTaskStore = defineStore('openTask', () => remoteRecord(getTask))
