<script setup>
import Button from 'primevue/button'
import { ref } from 'vue'

import WhatsAppButton from '@/components/common/WhatsAppButton.vue'
import { daysLateNow, formatDay, formatDays, formatMoney } from '@/lib/format.js'

/**
 * @typedef {object} Reminder
 * @property {string} contact_id
 * @property {string} name
 * @property {number} late_minor
 * @property {string} since the day of the oldest sale that is not paid
 * @property {number} agreed_days
 * @property {number} days_late
 * @property {string} text
 */

defineProps({
  reminders: {
    type: /** @type {import('vue').PropType<Reminder[]>} */ (Array),
    required: true,
  },
  currency: { type: String, default: 'INR' },
  /** With a button per text. BusinessOS sends nothing: the owner copies and sends. */
  canCopy: { type: Boolean, default: false },
})

/** The customer whose text was copied last, and whether the browser allowed it. */
const copied = ref(null)
const failed = ref(null)

/** @param {Reminder} reminder */
async function copy({ contact_id: id, text }) {
  copied.value = failed.value = null
  try {
    await navigator.clipboard.writeText(text)
    copied.value = id
  } catch {
    failed.value = id
  }
}
</script>

<template>
  <ul class="reminders">
    <li
      v-for="reminder in reminders"
      :key="reminder.contact_id"
    >
      <h4>
        <span>{{ reminder.name }}</span>
        <span class="nowrap amount">{{ formatMoney(reminder.late_minor, currency) }}</span>
      </h4>
      <small class="muted">
        Not paid since {{ formatDay(reminder.since) }}:
        {{ formatDays(daysLateNow(reminder.since, reminder.agreed_days)) }} later than
        agreed.
      </small>
      <blockquote>{{ reminder.text }}</blockquote>
      <div
        v-if="canCopy"
        class="copy"
      >
        <Button
          :label="copied === reminder.contact_id ? 'Copied' : 'Copy'"
          :aria-label="`Copy the text for ${reminder.name}`"
          severity="secondary"
          outlined
          size="small"
          @click="copy(reminder)"
        />
        <WhatsAppButton
          :contact-id="reminder.contact_id"
          :name="reminder.name"
          :text="reminder.text"
        />
        <small aria-live="polite">
          <template v-if="copied === reminder.contact_id">
            Now send it to {{ reminder.name }}.
          </template>
          <template v-else-if="failed === reminder.contact_id">
            Your browser did not allow this. Please select the text and copy it yourself.
          </template>
        </small>
      </div>
    </li>
  </ul>
</template>

<style scoped>
.reminders {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

h4 {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  margin: 0;
  font-weight: 600;
}

blockquote {
  margin: 0.5rem 0;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  overflow-wrap: anywhere;
  white-space: pre-line;
}

.copy {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
}
</style>
