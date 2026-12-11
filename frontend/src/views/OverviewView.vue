<script setup>
import { useRouter } from 'vue-router'

import CreateCompanyForm from '@/components/CreateCompanyForm.vue'
import EmptyPanel from '@/components/EmptyPanel.vue'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const router = useRouter()

// In this order on a phone too: what needs the owner comes first (design-v3 §11).
const panels = [
  {
    key: 'needs-you',
    title: 'Needs you',
    text: 'Nothing needs you right now. Requests for your approval will appear here.',
  },
  {
    key: 'brief',
    title: "Today's brief",
    text: 'Each morning your CEO will write a short summary of the business here.',
  },
  {
    key: 'numbers',
    title: 'Key numbers',
    text: 'The numbers that matter most for your kind of business will appear here.',
  },
  {
    key: 'team',
    title: 'Team today',
    text: 'What each employee did today will appear here, in short sentences.',
  },
]

function showOrg() {
  router.push({ name: 'company' })
}
</script>

<template>
  <section
    v-if="!session.currentMembership"
    class="page page-narrow"
  >
    <header>
      <h1>Set up your company</h1>
      <p class="muted">
        Pick the type of business closest to yours. BusinessOS sets up its departments and an AI
        team to match.
      </p>
    </header>
    <CreateCompanyForm @created="showOrg" />
  </section>

  <section
    v-else
    class="page"
  >
    <header class="page-header">
      <div>
        <h1>{{ session.currentMembership.company_name }}</h1>
        <p class="muted">
          What needs you, and how the business is doing.
        </p>
      </div>
    </header>
    <div class="panel-grid">
      <EmptyPanel
        v-for="panel in panels"
        :key="panel.key"
        :title="panel.title"
        :text="panel.text"
      />
    </div>
  </section>
</template>

<style scoped>
.panel-grid {
  display: grid;
  /* Two columns on a laptop (four panels make a square), one on a phone. */
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 26rem), 1fr));
  gap: 1rem;
}
</style>
