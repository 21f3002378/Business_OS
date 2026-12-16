<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, onBeforeUnmount, onMounted, ref, useTemplateRef } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import AppIcon from '@/components/AppIcon.vue'
import ReportProblem from '@/components/frame/ReportProblem.vue'
import { t } from '@/lib/i18n.js'
import { forPhone, menuOf } from '@/lib/menu.js'
import { useSessionStore } from '@/stores/session.js'

/** Behind one button: the companies, the pages that have no room on a phone, and logging out. */

const emit = defineEmits(['close'])

const session = useSessionStore()
const router = useRouter()
const box = useTemplateRef('box')

const rest = computed(() => (session.currentCompanyId ? forPhone(menuOf(session)).rest : []))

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

/** @param {string} id */
function choose(id) {
  session.selectCompany(id)
  emit('close')
}

/** @param {KeyboardEvent} event */
function escape(event) {
  if (event.key === 'Escape') emit('close')
}
/** A click anywhere else closes it; the buttons that open it decide for themselves. */
function outside(event) {
  if (box.value?.contains(event.target) || event.target.closest?.('[data-opens-account]')) return
  emit('close')
}
onMounted(() => {
  document.addEventListener('keydown', escape)
  document.addEventListener('pointerdown', outside)
  box.value?.focus()
})
onBeforeUnmount(() => {
  document.removeEventListener('keydown', escape)
  document.removeEventListener('pointerdown', outside)
})
</script>

<template>
  <div
    ref="box"
    class="account"
    role="dialog"
    aria-label="Your companies and account"
    tabindex="-1"
  >
    <nav
      v-if="rest.length"
      class="more-pages"
      aria-label="More pages"
    >
      <RouterLink
        v-for="entry in rest"
        :key="entry.name"
        :to="{ name: entry.name }"
        @click="emit('close')"
      >
        <AppIcon :name="entry.icon" />
        {{ entry.label }}
      </RouterLink>
    </nav>

    <p
      v-if="session.memberships.length"
      class="account-title"
    >
      Your companies
    </p>
    <ul>
      <li
        v-for="membership in session.memberships"
        :key="membership.company_id"
      >
        <button
          type="button"
          class="account-row company"
          :aria-pressed="membership.company_id === session.currentCompanyId"
          @click="choose(membership.company_id)"
        >
          {{ membership.company_name }}
          <small v-if="membership.is_sample">Sample</small>
        </button>
      </li>
    </ul>
    <RouterLink
      v-if="session.currentCompanyId"
      :to="{ name: 'new-company' }"
      class="account-row"
      @click="emit('close')"
    >
      Add company
    </RouterLink>

    <ReportProblem />

    <div
      class="account-language"
      role="group"
      :aria-label="t('language.label')"
    >
      <Button
        v-for="each in ['en', 'hi']"
        :key="each"
        type="button"
        :label="t(`language.${each}`)"
        size="small"
        :severity="(session.user?.language ?? 'en') === each ? 'primary' : 'secondary'"
        :outlined="(session.user?.language ?? 'en') !== each"
        :aria-pressed="(session.user?.language ?? 'en') === each"
        @click="session.chooseLanguage(each)"
      />
    </div>
    <p
      v-if="session.user?.language === 'hi'"
      class="muted account-partly"
    >
      {{ t('language.partly') }}
    </p>
    <div class="account-end">
      <span class="user-email">{{ session.user?.email }}</span>
      <Button
        label="Log out"
        severity="secondary"
        size="small"
        outlined
        :loading="loggingOut"
        @click="logout"
      />
    </div>
    <Message
      v-if="logoutError"
      severity="error"
    >
      {{ logoutError }}
    </Message>
  </div>
</template>

<style scoped>
.account {
  position: fixed;
  z-index: 30;
  top: 3.75rem;
  left: 0.75rem;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  width: min(19rem, calc(100vw - 1.5rem));
  max-height: calc(100dvh - 9rem);
  overflow: auto;
  padding: 0.75rem;
  border-radius: 14px;
  background: var(--p-content-background);
  box-shadow: 0 18px 50px rgb(11 42 30 / 25%);
  outline: none;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

.account-language {
  display: flex;
  gap: 0.5rem;
  padding: 0.25rem 0.625rem;
}

.account-title {
  padding: 0.25rem 0.625rem;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

.account-row,
.more-pages a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  width: 100%;
  padding: 0.625rem;
  border: 0;
  border-radius: 8px;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 500;
  text-align: left;
  text-decoration: none;
  cursor: pointer;
}

.account-row:hover,
.more-pages a:hover {
  background: var(--p-surface-100);
}

.company[aria-pressed='true'] {
  background: var(--p-primary-50);
  color: var(--p-primary-800);
}

.more-pages {
  display: none;
  border-bottom: 1px solid var(--p-content-border-color);
}

.more-pages a {
  justify-content: flex-start;
}

.account-end {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-top: 0.5rem;
  padding: 0.75rem 0.625rem 0;
  border-top: 1px solid var(--p-content-border-color);
}

.user-email {
  overflow-wrap: anywhere;
  color: var(--p-text-muted-color);
  font-size: 0.875rem;
}

@media (max-width: 47.99rem) {
  .account {
    top: auto;
    right: 0.5rem;
    bottom: 4.75rem;
    left: 0.5rem;
    width: auto;
  }

  .more-pages {
    display: block;
  }
}
</style>
