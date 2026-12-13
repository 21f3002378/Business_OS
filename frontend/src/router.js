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
    path: '/unavailable',
    name: 'unavailable',
    component: () => import('@/views/UnavailableView.vue'),
    meta: { public: true, skipSession: true },
  },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    children: [
      { path: '', name: 'overview', component: () => import('@/views/OverviewView.vue') },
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
        path: 'company',
        name: 'company',
        component: () => import('@/views/CompanyView.vue'),
        meta: { needsCompany: true },
      },
      {
        path: 'employees',
        name: 'employees',
        component: () => import('@/views/EmployeesView.vue'),
        meta: { needsCompany: true },
      },
      {
        path: 'money',
        name: 'money',
        component: () => import('@/views/MoneyView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
      {
        path: 'decisions',
        name: 'decisions',
        component: () => import('@/views/DecisionsView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
      {
        path: 'rules',
        name: 'rules',
        component: () => import('@/views/RulesView.vue'),
        meta: { needsCompany: true, needsOwner: true },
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
        path: 'import',
        name: 'import',
        component: () => import('@/views/ImportView.vue'),
        meta: { needsCompany: true, needsOwner: true },
      },
    ],
  },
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

    if (to.name === 'login') {
      return session.isLoggedIn ? safeRedirect(to.query.redirect) : true
    }
    if (to.meta.public) return true
    if (!session.isLoggedIn) {
      return { name: 'login', query: to.fullPath === '/' ? {} : { redirect: to.fullPath } }
    }
    if (to.meta.needsCompany && !session.currentCompanyId) return { name: 'overview' }
    if (!session.mayOpen(to.meta)) return { name: 'overview' }
    return true
  })
}

/**
 * @param {import('vue-router').RouterHistory} [history]
 * @returns {import('vue-router').Router}
 */
export function createAppRouter(history = createWebHistory()) {
  const router = createRouter({ history, routes })
  installGuards(router)
  return router
}
