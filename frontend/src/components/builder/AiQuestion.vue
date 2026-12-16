<script setup>
import Button from 'primevue/button'

/** May the AI read this real company? Asked once, before the company is made (D68, S16-03). */

defineProps({
  terms: {
    type: /** @type {import('vue').PropType<import('@/api/builder.js').Terms>} */ (Object),
    required: true,
  },
})

/** null: not answered yet. */
const answer = defineModel({ type: [Boolean, null], default: null })
</script>

<template>
  <section class="panel question">
    <h2>May the AI read this company?</h2>
    <p>
      If you allow it, your employees can read enquiries and write letters and reports for you. For
      that, parts of your records are sent to {{ terms.service }}, the AI of {{ terms.company }}. The
      names, phone numbers and email addresses of your customers are taken out first.
    </p>
    <ul>
      <li
        v-for="promise in terms.promises"
        :key="promise"
      >
        {{ promise }}
      </li>
    </ul>
    <p class="muted">
      If you say no, everything is still calculated and written in plain standard words. You can
      change this at any time under Control.
    </p>
    <div class="buttons">
      <Button
        type="button"
        label="Yes, allow it"
        :severity="answer === true ? 'primary' : 'secondary'"
        :outlined="answer !== true"
        :aria-pressed="answer === true"
        @click="answer = true"
      />
      <Button
        type="button"
        label="No, not now"
        :severity="answer === false ? 'primary' : 'secondary'"
        :outlined="answer !== false"
        :aria-pressed="answer === false"
        @click="answer = false"
      />
    </div>
  </section>
</template>
