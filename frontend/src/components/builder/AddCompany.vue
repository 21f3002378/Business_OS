<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { startDraft } from '@/api/builder.js'
import ArchivedCompanies from '@/components/builder/ArchivedCompanies.vue'
import DescribeForm from '@/components/builder/DescribeForm.vue'
import OpenDrafts from '@/components/builder/OpenDrafts.vue'
import CreateCompanyForm from '@/components/builder/CreateCompanyForm.vue'
import { useRemembered } from '@/composables/useRemembered.js'
import { useSessionStore } from '@/stores/session.js'

/** Every way to a company: describe it, go on with a description, or take the ready example. */

const router = useRouter()
const session = useSessionStore()
const { value: text, forget } = useRemembered('description', () => '')

const sending = ref(false)
const error = ref('')

/** @param {{ text: string, isSample: boolean, byHand: boolean, aiReads?: boolean | null, termsVersion?: number | null }} input */
async function describe(input) {
  sending.value = true
  error.value = ''
  try {
    const plan = await startDraft(input)
    forget()
    session.addDraft(plan)
    await router.push({ name: 'plan', params: { companyId: plan.company_id } })
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <OpenDrafts />
  <DescribeForm
    :text="text"
    :sending="sending"
    :error="error"
    @typed="text = $event"
    @send="describe"
  />
  <details>
    <summary>Start from a ready-made company instead</summary>
    <p class="muted">
      It has its departments, its AI team and, as a sample, its made-up records already.
    </p>
    <CreateCompanyForm @created="router.push({ name: 'office' })" />
  </details>
  <ArchivedCompanies />
</template>

<style scoped>
details {
  margin-top: 1rem;
}

details p {
  margin: 0.5rem 0 1rem;
}

summary {
  color: var(--p-primary-color);
  font-weight: 500;
  cursor: pointer;
}
</style>
