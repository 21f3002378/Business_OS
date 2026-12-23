import { createRouter, createWebHistory } from 'vue-router'

import { safeRedirect } from '@/lib/redirect.js'
import { useSessionStore } from '@/stores/session.js'

/** @type {import('vue-router').RouteRecordRaw[]} */
export const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true },
  },
  {
    // An owner makes their own login, while the admin has opened it
    path: '/register',
    name: 'register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { public: true },
  },
  {
    // The link that a person gets to join a company or to choose a new password
    path: '/join',
    name: 'join',
    component: () => import('@/views/JoinView.vue'),
    meta: { public: true },
  },
  {
    // Only for an admin; for everybody else the same page as for any wrong address
    path: '/control-room',
    name: 'control-room',
    component: () => import('@/views/ControlRoomView.vue'),
    meta: { needsAdmin: true },
  },
  {
    path: '/review/:token',
    name: 'review',
    component: () => import('@/views/ReviewPage.vue'),
    meta: { public: true, skipSession: true },
  },
  {
    path: '/unavailable',
    name: 'unavailable',
    component: () => import('@/views/UnavailableView.vue'),
    meta: { public: true, skipSession: true },
  },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    children: [
      { path: '', name: 'home', component: () => import('@/views/HomeView.vue') },
      {
        path: 'new-company',
        name: 'new-company',
        component: () => import('@/views/NewCompanyView.vue'),
        meta: { otherCompany: true },
      },
      {
        path: 'new-company/:companyId',
        name: 'plan',
        component: () => import('@/views/PlanView.vue'),
        // Not about the company whose name stands in the header
        meta: { otherCompany: true },
      },
      {
        path: 'office',
        name: 'office',
        component: () => import('@/views/OfficeView.vue'),
        meta: { needsCompany: true, fills: true },
      },
      {
        path: 'office/employee/:memberId',
        name: 'desk',
        component: () => import('@/views/DeskView.vue'),
        meta: { needsCompany: true, under: 'office' },
      },
      {
        path: 'lists',
        name: 'lists',
        component: () => import('@/views/ListsView.vue'),
        meta: { needsCompany: true, under: 'office' },
      },
      {
        path: 'lists/:listId',
        name: 'list',
        component: () => import('@/views/ListView.vue'),
        meta: { needsCompany: true, under: 'office' },
      },
      {
        path: 'first-steps',
        name: 'first-steps',
        component: () => import('@/views/FirstStepsView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
      {
        path: 'chat',
        name: 'chat',
        component: () => import('@/views/ChatView.vue'),
        meta: { needsCompany: true },
      },
      {
        path: 'my-work',
        name: 'my-work',
        component: () => import('@/views/MyWorkView.vue'),
        meta: { needsCompany: true },
      },
      {
        path: 'wallet',
        name: 'wallet',
        component: () => import('@/views/WalletView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
      {
        path: 'money',
        name: 'money',
        component: () => import('@/views/MoneyView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
      {
        path: 'money/report',
        name: 'report',
        component: () => import('@/views/ReportView.vue'),
        // A page of "Money", so the menu keeps that marked
        meta: { needsCompany: true, needsOwner: true, under: 'money' },
      },
      {
        path: 'money/numbers',
        name: 'numbers',
        component: () => import('@/views/NumbersView.vue'),
        meta: { needsCompany: true, needsOwner: true, under: 'money' },
      },
      {
        path: 'control',
        name: 'control',
        component: () => import('@/views/ControlView.vue'),
        meta: { needsCompany: true, needsOwner: true },
        redirect: { name: 'decisions' },
        children: [
          {
            path: 'decisions',
            name: 'decisions',
            component: () => import('@/views/DecisionsView.vue'),
          },
          { path: 'rules', name: 'rules', component: () => import('@/views/RulesView.vue') },
          {
            // Your own versions of the company's workflows (S47-10)
            path: 'workflows',
            name: 'workflows',
            component: () => import('@/views/WorkflowsView.vue'),
          },
          { path: 'team', name: 'team', component: () => import('@/views/TeamView.vue') },
          {
            // Make your own post, and the page of one (S47-09)
            path: 'team/own/:key?',
            name: 'own-post',
            component: () => import('@/views/OwnPostView.vue'),
            meta: { under: 'team' },
          },
          {
            path: 'this-company',
            name: 'this-company',
            component: () => import('@/views/ThisCompanyView.vue'),
          },
          { path: 'use', name: 'use', component: () => import('@/views/UseView.vue') },
          { path: 'files', name: 'files', component: () => import('@/views/FilesView.vue') },
          {
            path: 'machines',
            name: 'machines',
            component: () => import('@/views/MachinesView.vue'),
          },
        ],
      },
      {
        path: 'stock',
        name: 'stock',
        component: () => import('@/views/StockView.vue'),
        meta: { needsCompany: true, needsPack: 'inventory' },
      },
      {
        path: 'clients',
        name: 'clients',
        component: () => import('@/views/ClientsView.vue'),
        meta: { needsCompany: true, needsOwner: true, needsPack: 'client_work' },
      },
      {
        // The social media team's page (S46-11, D292)
        path: 'social',
        name: 'social',
        component: () => import('@/views/SocialView.vue'),
        meta: { needsCompany: true, needsOwner: true, needsPack: 'social' },
      },
      {
        path: 'import',
        name: 'import',
        component: () => import('@/views/ImportView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
    ],
  },
  // Pages that have another name since sprint 9
  { path: '/company', redirect: (to) => ({ name: 'office', query: to.query }) },
  { path: '/admin', redirect: { name: 'control-room' } },
  {
    path: '/employees',
    redirect: (to) => ({ name: 'office', query: { ...to.query, view: 'list' } }),
  },
  // Lists are under Office; the review list once said Control (S29-09)
  { path: '/control/lists', redirect: (to) => ({ name: 'lists', query: to.query }) },
  { path: '/decisions', redirect: (to) => ({ name: 'decisions', query: to.query }) },
  { path: '/rules', redirect: (to) => ({ name: 'rules', query: to.query }) },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { public: true },
  },
]

/**
 * Logged-out visitors go to the login page; pages about a company need one.
 * @param {import('vue-router').Router} router
 */
export function installGuards(router) {
  router.beforeEach(async (to) => {
    if (to.meta.skipSession) return true
    const session = useSessionStore()
    try {
      await session.ensureLoaded()
    } catch {
      return { name: 'unavailable', query: { redirect: to.fullPath } }
    }

    if (to.name === 'register' && session.isLoggedIn) return { name: 'home' }
    if (to.name === 'login') {
      return session.isLoggedIn ? safeRedirect(to.query.redirect) : true
    }
    if (to.meta.public) return true
    if (!session.isLoggedIn) {
      return { name: 'login', query: to.fullPath === '/' ? {} : { redirect: to.fullPath } }
    }
    if (to.meta.needsCompany && !session.currentCompanyId) return { name: 'home' }
    if (to.meta.needsAdmin && !session.isAdmin) return { name: 'not-found', params: { pathMatch: to.path.slice(1).split('/') }, query: to.query, hash: to.hash }
    if (!session.mayOpen(to.meta)) return { name: 'home' }
    return true
  })
}

/**
 * @param {import('vue-router').RouterHistory} [history]
 * @returns {import('vue-router').Router}
 */
export function createAppRouter(history = createWebHistory()) {
  const router = createRouter({
    history,
    routes,
    // A link such as /control/this-company#ai lands on that part of the page
    scrollBehavior(to) {
      if (to.hash) return { el: to.hash }
      return undefined
    },
  })
  installGuards(router)
  return router
}
