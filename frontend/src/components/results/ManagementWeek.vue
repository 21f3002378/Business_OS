<script setup>
import { computed } from 'vue'

import ProposalCards from '@/components/results/ProposalCards.vue'
import { useOrgStore } from '@/stores/org.js'

/**
 * The result of the weekly look (`org.manage`, S45-06): what the CEO found, the cards it made
 * (still open ones with their buttons), the week's numbers and each team's health. Every word is
 * code's (D273).
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/management.js').ManagementWeek>} */
  result: { type: Object, required: true },
})

const org = useOrgStore()
const head = computed(() => org.head?.display_name ?? 'The CEO')

const ids = computed(() => props.result.proposal_ids ?? [])
/** The CEO's step needed help: its headline says why. */
const neededHelp = computed(() => !ids.value.length && /could not/i.test(props.result.headline ?? ''))
const health = computed(() => (props.result.health ?? []).filter((team) => team.lines?.length))
const numbers = computed(() => props.result.numbers ?? [])
</script>

<template>
  <div class="week">
    <p
      v-if="ids.length || neededHelp"
      class="headline"
      :class="{ help: neededHelp }"
    >
      {{ result.headline }}
    </p>
    <p
      v-else
      class="headline"
    >
      {{ head }} looked at the week. Nothing to propose.
    </p>

    <ProposalCards
      v-if="ids.length"
      :only="ids"
    />

    <section v-if="numbers.length">
      <h3>The week’s numbers</h3>
      <ul>
        <li
          v-for="(line, at) in numbers"
          :key="at"
        >
          {{ line }}
        </li>
      </ul>
    </section>

    <section v-if="health.length">
      <h3>How the teams are doing</h3>
      <div
        v-for="team in health"
        :key="team.team"
        class="team"
      >
        <h4>{{ team.team }}</h4>
        <ul>
          <li
            v-for="(line, at) in team.lines"
            :key="at"
          >
            {{ line }}
          </li>
        </ul>
      </div>
    </section>
  </div>
</template>

<style scoped>
.week {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.headline {
  margin: 0;
  font-size: 1.2rem;
  font-weight: 600;
}

.headline.help {
  color: var(--p-amber-700);
}

h3 {
  margin: 0 0 0.35rem;
  font-size: 0.95rem;
}

h4 {
  margin: 0.5rem 0 0.25rem;
  font-size: 0.875rem;
  color: var(--p-text-muted-color);
}

ul {
  display: grid;
  gap: 0.2rem;
  margin: 0;
  padding-left: 1.1rem;
}
</style>
