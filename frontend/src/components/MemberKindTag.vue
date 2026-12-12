<script setup>
import Tag from 'primevue/tag'

import { memberKindLabel } from '@/lib/labels.js'

defineProps({
  /** 'ai' or 'human' */
  kind: { type: String, required: true },
})
</script>

<template>
  <Tag
    :value="memberKindLabel(kind)"
    :severity="kind === 'ai' ? 'info' : 'secondary'"
    class="member-kind-tag"
  />
</template>

<style scoped>
.member-kind-tag {
  font-size: 0.75rem;
}
</style>
