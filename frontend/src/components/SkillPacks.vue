<script setup>
import Button from 'primevue/button'
import { ref, watch } from 'vue'

import { listPacks } from '@/api/skillPacks.js'

/** "Which kind?": the packs that fit the job title. One click gives the skills as words. */

const props = defineProps({ title: { type: String, default: '' } })
const emit = defineEmits(['pick'])

/** @type {import('vue').Ref<import('@/api/skillPacks.js').Pack[]>} */
const packs = ref([])
let timer = 0

watch(
  () => props.title,
  (title) => {
    clearTimeout(timer)
    if (title.trim().length < 3) {
      packs.value = []
      return
    }
    timer = setTimeout(async () => {
      try {
        packs.value = (await listPacks(title)).packs
      } catch {
        packs.value = []
      }
    }, 300)
  },
  { immediate: true },
)
</script>

<template>
  <div
    v-if="packs.length"
    class="packs"
    role="group"
    aria-label="Which kind?"
  >
    <span class="muted">Which kind?</span>
    <Button
      v-for="pack in packs"
      :key="pack.key"
      type="button"
      :label="pack.label"
      size="small"
      severity="secondary"
      outlined
      @click="emit('pick', pack.words)"
    />
  </div>
</template>

<style scoped>
.packs {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
