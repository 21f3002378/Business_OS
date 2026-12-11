<script setup>
import Card from 'primevue/card'

defineProps({
  title: { type: String, required: true },
  text: { type: String, required: true },
})
</script>

<template>
  <Card class="empty-panel">
    <template #title>
      <h2>{{ title }}</h2>
    </template>
    <template #content>
      <p class="muted">
        {{ text }}
      </p>
    </template>
  </Card>
</template>

<style scoped>
.empty-panel {
  height: 100%;
}
</style>
