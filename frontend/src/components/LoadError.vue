<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'

defineProps({
  /** What went wrong, in plain words. */
  message: { type: String, required: true },
})

const emit = defineEmits(['retry'])
</script>

<template>
  <Message severity="error">
    {{ message }}
    <Button
      label="Try again"
      link
      size="small"
      @click="emit('retry')"
    />
  </Message>
</template>
