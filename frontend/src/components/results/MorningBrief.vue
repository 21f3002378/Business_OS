<script setup>
import { computed } from 'vue'

import { formatDay } from '@/lib/format.js'

const props = defineProps({
  /** The result of an "org.morning_brief" task. Lists and numbers come from the records. */
  result: { type: Object, required: true },
})

const lists = computed(() =>
  [
    { title: 'Waits for you', ...props.result.waiting },
    { title: 'Done without asking you', ...props.result.told },
    { title: 'Finished since yesterday', ...props.result.done },
  ].filter(({ total }) => total),
)
</script>

<template>
  <div class="brief">
    <div>
      <p class="headline">
        {{ result.headline }}
      </p>
      <p>{{ result.advice }}</p>
    </div>
    <section
      v-for="list in lists"
      :key="list.title"
    >
      <h3>{{ list.title }}</h3>
      <ul>
        <li
          v-for="line in list.first"
          :key="line.task_id"
        >
          {{ line.who }}: {{ line.text }}
        </li>
        <li
          v-if="list.total > list.first.length"
          class="muted"
        >
          and {{ list.total - list.first.length }} more
        </li>
      </ul>
    </section>
    <section v-if="result.numbers.length">
      <h3>Key numbers that morning</h3>
      <dl>
        <template
          v-for="number in result.numbers"
          :key="number.label"
        >
          <dt>{{ number.label }}</dt>
          <dd>
            {{ number.value }}
            <small
              v-if="number.note"
              class="muted"
            >{{ number.note }}</small>
          </dd>
        </template>
      </dl>
    </section>
    <small class="muted">From your records on {{ formatDay(result.day) }}.</small>
  </div>
</template>

<style scoped>
.brief {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  overflow-wrap: anywhere;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}

dl {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.25rem 1rem;
  margin: 0.25rem 0 0;
}

dt {
  color: var(--p-text-muted-color);
}

dd {
  margin: 0;
}

dd small {
  display: block;
}
</style>
