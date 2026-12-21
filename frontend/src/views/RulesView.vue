<script setup>
import { computed, watch } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import RuleForm from '@/components/control/RuleForm.vue'
import WhatRuns from '@/components/control/WhatRuns.vue'
import { ruleLabel } from '@/lib/labels.js'
import { useRulesStore } from '@/stores/control.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const org = useOrgStore()
const rules = useRulesStore()

const load = () => rules.load(session.currentCompanyId)

watch(
  () => session.currentCompanyId,
  (companyId) => {
    if (!companyId) return
    org.load(companyId)
    load()
  },
  { immediate: true },
)

const actions = computed(() =>
  (rules.data?.actions ?? []).map((action) => ({
    action,
    saved:
      rules.data.policies.find(
        (rule) => rule.tool_key === action.tool_key && rule.applies_to === 'all',
      ) ?? null,
  })),
)

/** Rules for one employee or one kind of job. They are made outside this page. */
const special = computed(() =>
  (rules.data?.policies ?? [])
    .filter((rule) => rule.applies_to !== 'all')
    .map((rule) => {
      const label = rules.data.actions.find((a) => a.tool_key === rule.tool_key)?.label
      const who =
        rule.applies_to === 'member'
          ? org.nameOf(rule.target)
          : (org.graph?.members.find((m) => m.role_key === rule.target)?.title ?? rule.target)
      return { id: rule.id, text: `${label ?? rule.tool_key}, ${who}: ${ruleLabel(rule.rule)}` }
    }),
)
</script>

<template>
  <section class="page">
    <header class="page-header">
      <div>
        <h1>Rules</h1>
        <p class="muted">
          What your employees may do without asking you. Until you change something here, they always
          ask.
        </p>
      </div>
    </header>

    <WhatRuns
      v-if="session.isOwner && session.currentCompanyId"
      :company-id="session.currentCompanyId"
    />

    <LoadError
      v-if="rules.error"
      :message="rules.error.message"
      @retry="load"
    />
    <p
      v-else-if="!rules.data"
      class="muted"
    >
      Loading the rules...
    </p>
    <template v-else>
      <div
        v-for="{ action, saved } in actions"
        :key="`${session.currentCompanyId}-${action.tool_key}`"
        class="panel"
      >
        <RuleForm
          :company-id="session.currentCompanyId"
          :action="action"
          :saved="saved"
          :currency="rules.data.currency"
          @saved="load"
        />
      </div>
      <section
        v-if="special.length"
        class="section"
      >
        <h2>Rules for single employees</h2>
        <ul>
          <li
            v-for="rule in special"
            :key="rule.id"
          >
            {{ rule.text }}
          </li>
        </ul>
      </section>
      <p class="muted">
        An employee on probation asks you before every change, whatever you choose here. Hiring
        somebody always needs your yes.
      </p>
    </template>
  </section>
</template>

<style scoped>
ul {
  margin: 0;
  padding-left: 1.25rem;
}
</style>
