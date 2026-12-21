<script setup>
import ReminderTexts from '@/components/results/ReminderTexts.vue'

defineProps({
  /** The result of a "fin.payment_reminders" task. */
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="result">
    <p class="headline">
      {{ result.headline }}
    </p>
    <ReminderTexts
      v-if="result.reminders.length"
      :reminders="result.reminders"
      :currency="result.currency"
    />
  </div>
</template>

<style scoped>
.result {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}
</style>
