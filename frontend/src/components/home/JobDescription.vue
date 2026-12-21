<script setup>
import Message from 'primevue/message'
import { computed, ref } from 'vue'

import { resultViews } from '@/components/results/index.js'

/** The job description of somebody who is not hired yet, as the owner decides on it. */

const props = defineProps({
  /** The card of an "org.hire" request. Written by the software from its own list of work. */
  job: { type: Object, required: true },
})

const lists = computed(() =>
  [
    { title: `What ${props.job.name} does`, lines: props.job.responsibilities },
    { title: `What ${props.job.name} may see`, lines: props.job.may_see },
    { title: 'Only with your yes', lines: props.job.must_ask },
    { title: `What ${props.job.name} does not do`, lines: props.job.out_of_scope },
  ].filter(({ lines }) => lines.length),
)

/** The work whose practice result is open. */
const opened = ref(null)
</script>

<template>
  <div class="job">
    <p>{{ job.purpose }}</p>

    <Message
      v-if="job.cannot.length"
      severity="warn"
    >
      <p>Nobody can do this part of your wish yet:</p>
      <ul>
        <li
          v-for="part in job.cannot"
          :key="part"
        >
          {{ part }}
        </li>
      </ul>
    </Message>
    <Message
      v-for="note in job.notes"
      :key="note"
      severity="info"
    >
      {{ note }}
    </Message>

    <dl>
      <template
        v-for="work in job.work"
        :key="work.title"
      >
        <dt>{{ work.title }}</dt>
        <dd>{{ work.when }}</dd>
      </template>
      <template v-if="job.department">
        <dt>Department</dt>
        <dd>{{ job.department }}</dd>
      </template>
      <dt>Reports to</dt>
      <dd>{{ job.reports_to }}</dd>
    </dl>

    <section
      v-for="list in lists"
      :key="list.title"
    >
      <h4>{{ list.title }}</h4>
      <ul>
        <li
          v-for="line in list.lines"
          :key="line"
        >
          {{ line }}
        </li>
      </ul>
    </section>

    <section class="practice">
      <h4>Practice with your records</h4>
      <small class="muted">Nothing was saved or sent.</small>
      <div
        v-for="trial in job.practice"
        :key="trial.type"
      >
        <p>
          <strong>{{ trial.title }}:</strong>
          {{ trial.ok ? trial.says : `This did not work. ${trial.says}` }}
        </p>
        <template v-if="trial.result && resultViews[trial.type]">
          <button
            type="button"
            class="link-button"
            :aria-expanded="opened === trial.type"
            @click="opened = opened === trial.type ? null : trial.type"
          >
            {{ opened === trial.type ? 'Hide the result' : 'See the result' }}
          </button>
          <component
            :is="resultViews[trial.type]"
            v-if="opened === trial.type"
            :result="trial.result"
            class="trial"
          />
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.job {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.25rem 1rem;
  margin: 0;
}

dt {
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
}

h4 {
  margin: 0;
  font-weight: 600;
}

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}

.practice {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.trial {
  margin-top: 0.75rem;
  padding: 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
}
</style>
