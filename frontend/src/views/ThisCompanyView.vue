<script setup>
import { watch } from 'vue'

import AiAgreement from '@/components/AiAgreement.vue'
import ArchiveCompany from '@/components/ArchiveCompany.vue'
import FillWithRecords from '@/components/builder/FillWithRecords.vue'
import FollowUpDays from '@/components/FollowUpDays.vue'
import KeepInHand from '@/components/KeepInHand.vue'
import MyData from '@/components/MyData.vue'
import NoticeSwitch from '@/components/NoticeSwitch.vue'
import OrderFormPanel from '@/components/OrderFormPanel.vue'
import PeoplePanel from '@/components/people/PeoplePanel.vue'
import SpeechAgreement from '@/components/SpeechAgreement.vue'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** What belongs to the company itself: its AI, made-up records, and putting it away. */

const session = useSessionStore()
const org = useOrgStore()

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (companyId) org.load(companyId)
  },
  { immediate: true },
)
</script>

<template>
  <section class="page page-narrow">
    <header>
      <h1>This company</h1>
      <p class="muted">
        {{ session.currentMembership?.company_name }}
      </p>
      <p v-if="org.graph?.lines.length">
        {{ org.graph.lines.join(' · ') }}
      </p>
    </header>

    <FillWithRecords
      v-if="session.currentMembership?.is_sample"
      :company-id="session.currentCompanyId"
    />

    <KeepInHand
      v-if="session.isOwner"
      :key="`keep-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />

    <FollowUpDays
      v-if="session.isOwner && session.hasPack('client_work')"
      :key="`follow-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />

    <OrderFormPanel
      v-if="session.isOwner && session.hasPack('client_work')"
      :key="`form-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />

    <PeoplePanel
      v-if="session.isOwner"
      :key="`people-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />

    <AiAgreement
      v-if="session.currentMembership && !session.currentMembership.is_sample"
      :key="session.currentCompanyId"
      :company-id="session.currentCompanyId"
    />

    <SpeechAgreement
      v-if="session.isOwner && session.currentMembership && !session.currentMembership.is_sample"
      :key="`speech-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
    />

    <NoticeSwitch v-if="session.isOwner" />

    <MyData
      v-if="session.isOwner && session.currentMembership"
      :key="`data-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
      :name="session.currentMembership.company_name"
    />

    <ArchiveCompany
      v-if="session.currentMembership"
      :key="`archive-${session.currentCompanyId}`"
      :company-id="session.currentCompanyId"
      :name="session.currentMembership.company_name"
    />
  </section>
</template>
