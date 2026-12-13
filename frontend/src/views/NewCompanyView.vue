<script setup>
import { useRouter } from 'vue-router'

import ArchivedCompanies from '@/components/ArchivedCompanies.vue'
import CreateCompanyForm from '@/components/CreateCompanyForm.vue'

const router = useRouter()

function showOrg() {
  router.push({ name: 'company' })
}
</script>

<template>
  <section class="page page-narrow">
    <header>
      <h1>Add a company</h1>
      <p class="muted">
        Each company has its own team and records. A sample company keeps its made-up data
        separate from your real one.
      </p>
    </header>
    <CreateCompanyForm @created="showOrg" />
    <ArchivedCompanies />
  </section>
</template>
