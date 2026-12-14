<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import BrandMark from '@/components/BrandMark.vue'
import SampleBanner from '@/components/SampleBanner.vue'
import TaskDrawer from '@/components/TaskDrawer.vue'
import { useOpenTask } from '@/composables/useOpenTask.js'
import { useStream } from '@/composables/useStream.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const router = useRouter()
const route = useRoute()
const { openTaskId, openTask, closeTask } = useOpenTask()
useStream()

const companyOptions = computed(() =>
  session.memberships.map((m) => ({ label: m.company_name, value: m.company_id })),
)

// The user can switch to a company where the page on screen is not for them
watch(
  () => session.currentCompanyId,
  () => {
    if (!session.mayOpen(route.meta)) router.replace({ name: 'overview' })
    // A task belongs to the company that was on screen
    else if (openTaskId.value) closeTask()
  },
)

const loggingOut = ref(false)
const logoutError = ref('')

async function logout() {
  loggingOut.value = true
  logoutError.value = ''
  try {
    await session.logout()
    // A full page load, so nothing of this session stays in memory.
    window.location.assign(router.resolve({ name: 'login' }).href)
  } catch (error) {
    logoutError.value = error.message
    loggingOut.value = false
  }
}
</script>

<template>
  <div class="app">
    <header class="app-header">
      <RouterLink
        :to="{ name: 'overview' }"
        class="brand"
      >
        <BrandMark />
        BusinessOS
      </RouterLink>

      <nav
        v-if="session.currentCompanyId"
        class="app-nav"
        aria-label="Main"
      >
        <RouterLink :to="{ name: 'overview' }">
          Overview
        </RouterLink>
        <RouterLink :to="{ name: 'company' }">
          Company
        </RouterLink>
        <RouterLink :to="{ name: 'employees' }">
          Employees
        </RouterLink>
        <RouterLink
          v-if="session.isOwner && session.hasPack('client_work')"
          :to="{ name: 'clients' }"
        >
          Clients
        </RouterLink>
        <RouterLink
          v-if="session.isOwner"
          :to="{ name: 'money' }"
        >
          Money
        </RouterLink>
        <RouterLink
          v-if="session.hasPack('inventory')"
          :to="{ name: 'stock' }"
        >
          Stock
        </RouterLink>
        <template v-if="session.isOwner">
          <RouterLink :to="{ name: 'decisions' }">
            Decisions
          </RouterLink>
          <RouterLink :to="{ name: 'rules' }">
            Rules
          </RouterLink>
        </template>
      </nav>

      <div class="app-header-end">
        <Select
          v-if="companyOptions.length > 1"
          :model-value="session.currentCompanyId"
          :options="companyOptions"
          option-label="label"
          option-value="value"
          aria-label="Company"
          size="small"
          class="company-select"
          @update:model-value="session.selectCompany"
        />
        <span
          v-else-if="session.currentMembership"
          class="company-name"
        >
          {{ session.currentMembership.company_name }}
        </span>
        <RouterLink
          v-if="session.currentCompanyId"
          :to="{ name: 'new-company' }"
          class="header-link"
        >
          Add company
        </RouterLink>
        <span class="user-email">{{ session.user?.email }}</span>
        <Button
          label="Log out"
          severity="secondary"
          size="small"
          text
          :loading="loggingOut"
          @click="logout"
        />
      </div>
    </header>

    <SampleBanner v-if="session.currentMembership?.is_sample && !route.meta.otherCompany" />

    <Message
      v-if="logoutError"
      severity="error"
      class="app-message"
    >
      {{ logoutError }}
    </Message>

    <main>
      <RouterView />
    </main>

    <TaskDrawer
      v-if="session.currentCompanyId"
      :company-id="session.currentCompanyId"
      :task-id="openTaskId"
      @close="closeTask"
      @open="openTask"
    />
  </div>
</template>

<style scoped>
.app {
  min-height: 100vh;
}

.app-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1.5rem;
  padding: 0.625rem 1rem;
  border-bottom: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  color: var(--p-text-color);
  font-size: 1.125rem;
  font-weight: 700;
  text-decoration: none;
}

.app-nav {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
}

.app-nav a {
  padding: 0.375rem 0.75rem;
  border-radius: 6px;
  color: var(--p-text-muted-color);
  font-weight: 500;
  text-decoration: none;
}

.app-nav a:hover {
  background: var(--p-surface-100);
  color: var(--p-text-color);
}

.app-nav a.router-link-exact-active {
  background: var(--p-primary-50);
  color: var(--p-primary-700);
}

.app-header-end {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  margin-left: auto;
}

.company-name {
  font-weight: 600;
}

.company-select {
  min-width: 12rem;
}

.header-link {
  color: var(--p-primary-color);
  font-size: 0.875rem;
  font-weight: 500;
  text-decoration: none;
}

.header-link:hover {
  text-decoration: underline;
}

.user-email {
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.app-message {
  margin: 1rem auto 0;
  max-width: 72rem;
}
</style>
