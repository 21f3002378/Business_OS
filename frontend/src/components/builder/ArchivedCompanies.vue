<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { restoreCompany } from '@/api/companies.js'
import { useSessionStore } from '@/stores/session.js'

/** The companies that were put away, each with a way back. */

const session = useSessionStore()
const router = useRouter()

/** The company that is on its way back. @type {import('vue').Ref<string | null>} */
const sending = ref(null)
const error = ref('')

/** @param {string} companyId */
async function bringBack(companyId) {
  if (sending.value) return
  sending.value = companyId
  error.value = ''
  try {
    await restoreCompany(companyId)
    session.selectCompany(companyId)
    await session.load()
    router.push({ name: 'home' })
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = null
  }
}
</script>

<template>
  <section
    v-if="session.archived.length"
    class="archived"
  >
    <h2>Archived companies</h2>
    <p class="muted">
      Their AI employees do nothing. All records are still there.
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <ul>
      <li
        v-for="company in session.archived"
        :key="company.company_id"
      >
        <span data-own-words>{{ company.company_name }}</span>
        <Button
          v-if="company.role === 'owner'"
          label="Bring back"
          severity="secondary"
          outlined
          size="small"
          :aria-label="`Bring back ${company.company_name}`"
          :loading="sending === company.company_id"
          :disabled="sending !== null"
          @click="bringBack(company.company_id)"
        />
      </li>
    </ul>
  </section>
</template>

<style scoped>
.archived {
  margin-top: 2rem;
}

ul {
  margin: 0.75rem 0 0;
  padding: 0;
  list-style: none;
}

li {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  padding: 0.5rem 0;
  border-top: 1px solid var(--p-content-border-color);
}
</style>
