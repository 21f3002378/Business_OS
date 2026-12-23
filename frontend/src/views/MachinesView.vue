<script setup>
import { computed, ref, watch } from 'vue'

import { getMachines } from '@/api/media.js'
import LoadError from '@/components/common/LoadError.vue'
import { formatMoment } from '@/lib/format.js'
import { useSessionStore } from '@/stores/session.js'

/** The computers that do video work, what each can do, and what to do for what it cannot. */

const session = useSessionStore()
const found = ref(null)
const failed = ref('')

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId) return
  failed.value = ''
  try {
    found.value = await getMachines(companyId)
  } catch (error) {
    failed.value = error.message
  }
}

watch(() => session.currentCompanyId, load, { immediate: true })

/** One line of what the machine has, in plain words. */
const facts = computed(() =>
  (found.value?.machines ?? []).map((machine) => {
    const f = machine.facts
    const parts = [
      f.cores ? `${f.cores} cores` : null,
      f.ram_gb ? `${f.ram_gb} GB memory` : null,
      f.gpu ? `${f.gpu.name}, ${Math.round(f.gpu.memory_mb / 1024)} GB` : 'no graphics card',
      f.free_disk_gb ? `${f.free_disk_gb} GB free` : null,
    ]
    return parts.filter(Boolean).join(' · ')
  }),
)
</script>

<template>
  <section class="machines">
    <h1>Machines</h1>
    <p class="muted">
      The computers that do video work for you. Each one says every minute that it is here, and what it can do.
    </p>
    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="found?.hint"
      class="panel"
    >
      {{ found.hint }}
    </p>

    <article
      v-for="(machine, index) in found?.machines ?? []"
      :key="machine.name"
      class="panel machine"
    >
      <header>
        <h3>{{ machine.name }}</h3>
        <small class="muted">
          {{ machine.seen_lately ? 'Here now' : 'Not seen lately' }}, last seen
          {{ formatMoment(machine.last_seen) }}
        </small>
      </header>
      <p class="muted">
        {{ facts[index] }}
      </p>

      <h4>Can do</h4>
      <ul>
        <li
          v-for="each in machine.can"
          :key="each.ability"
        >
          {{ each.label }}
        </li>
        <li
          v-if="!machine.can.length"
          class="muted"
        >
          Nothing yet.
        </li>
      </ul>

      <template v-if="machine.cannot.length">
        <h4>Cannot do yet</h4>
        <ul>
          <li
            v-for="each in machine.cannot"
            :key="each.ability"
          >
            {{ each.label }}
            <small class="muted">{{ each.fix }}</small>
          </li>
        </ul>
      </template>
    </article>
  </section>
</template>

<style scoped>
.panel {
  padding: 1rem;
}

.machines {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.machine ul {
  list-style: none;
  margin: 0 0 0.8rem;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.machine li small {
  display: block;
}

.machine h4 {
  margin: 0.4rem 0 0.4rem;
}
</style>
