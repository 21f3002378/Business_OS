<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import { computed, nextTick, useId, useTemplateRef } from 'vue'

import { newUid } from '@/stores/ownPosts.js'

/**
 * The owner's own sorts of a sort work (S47-09): a name and a few words each, and a tick for a
 * sort that always goes to the owner. **Add a sort** up to the most (8); at least two.
 *
 * v-model: the sorts (`[{uid, key?, label, means, to_owner}]`). Props: `bounds` (the form's).
 */

const sorts = defineModel({ type: Array, required: true })
const props = defineProps({
  bounds: { type: Object, default: () => ({}) },
})

const id = useId()
const box = useTemplateRef('box')
const range = computed(() => props.bounds.sorts ?? [2, 8])

async function add() {
  if (sorts.value.length >= range.value[1]) return
  sorts.value.push({ uid: newUid(), label: '', means: '', to_owner: false })
  await nextTick()
  const names = box.value?.querySelectorAll('input[data-sort-name]')
  names?.[names.length - 1]?.focus()
}

function drop(uid) {
  if (sorts.value.length <= range.value[0]) return
  sorts.value = sorts.value.filter((sort) => sort.uid !== uid)
}
</script>

<template>
  <div
    ref="box"
    class="sorts"
  >
    <p class="field-help">
      Each message gets one of these. Name each sort and say in a few words what it is.
    </p>
    <ol class="rows">
      <li
        v-for="(sort, index) in sorts"
        :key="sort.uid"
        class="row"
      >
        <div class="names">
          <InputText
            v-model="sort.label"
            data-sort-name
            :maxlength="bounds.sort_label ?? 40"
            :aria-label="`Name of sort ${index + 1}`"
            placeholder="Name, for example: Price question"
          />
          <InputText
            v-model="sort.means"
            :maxlength="bounds.sort_means ?? 200"
            :aria-label="`What sort ${index + 1} means`"
            placeholder="A few words: asks what something costs"
          />
        </div>
        <div class="extras">
          <span class="check-field">
            <Checkbox
              v-model="sort.to_owner"
              :input-id="`${id}-owner-${sort.uid}`"
              binary
            />
            <label :for="`${id}-owner-${sort.uid}`">Always to me</label>
          </span>
          <Button
            v-if="sorts.length > range[0]"
            label="Take away"
            text
            size="small"
            severity="secondary"
            :aria-label="`Take away sort ${index + 1}`"
            @click="drop(sort.uid)"
          />
        </div>
      </li>
    </ol>
    <Button
      v-if="sorts.length < range[1]"
      label="Add a sort"
      text
      size="small"
      class="add"
      @click="add"
    />
  </div>
</template>

<style scoped>
.sorts {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.row {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  padding: 0.625rem;
  border-radius: 8px;
  background: var(--p-surface-50);
}

.names {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: 0.375rem;
}

@media (max-width: 560px) {
  .names {
    grid-template-columns: minmax(0, 1fr);
  }
}

.extras {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.25rem;
}

.check-field label {
  font-weight: 400;
}

.add {
  align-self: flex-start;
}
</style>
