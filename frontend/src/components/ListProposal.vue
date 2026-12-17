<script setup>
/** A proposed list on a request card: its fields, and three made-up lines to see it. */

defineProps({
  proposal: { type: Object, required: true },
})

const KINDS = {
  text: 'Words',
  long_text: 'A longer text',
  number: 'A number',
  money: 'An amount',
  date: 'A date',
  yes_no: 'Yes or no',
  choice: 'One of',
  phone: 'A phone number',
  link_contact: 'A customer or seller',
  link_member: 'Somebody of the team',
}

function reminderWords(reminder) {
  if (reminder.days_before === 0) return 'You are reminded on the day itself.'
  if (reminder.days_before === 1) return 'You are reminded 1 day before.'
  return `You are reminded ${reminder.days_before} days before.`
}
</script>

<template>
  <section class="proposal">
    <p
      v-if="proposal.purpose"
      data-own-words
    >
      {{ proposal.purpose }}
    </p>
    <div class="table">
      <table>
        <thead>
          <tr>
            <th
              v-for="field in proposal.fields"
              :key="field.label"
              scope="col"
              data-own-words
            >
              {{ field.label }}
              <small>
                {{ KINDS[field.kind] }}<template v-if="field.options">: {{ field.options.join(', ') }}</template>
              </small>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(row, at) in proposal.rows"
            :key="at"
          >
            <td
              v-for="(value, column) in row"
              :key="column"
            >
              {{ proposal.fields[column].kind === 'money' ? `₹${value / 100}` : value }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p class="muted">
      The lines are made up, to show you the list. Nothing is saved.
    </p>
    <p
      v-if="proposal.reminder"
      class="muted"
    >
      <span data-own-words>{{ proposal.reminder.field }}:</span> {{ reminderWords(proposal.reminder) }}
    </p>
    <p
      v-if="proposal.change.length"
      class="muted"
    >
      Besides you, these may change it: {{ proposal.change.join(', ') }}
    </p>
    <p
      v-if="proposal.see.length"
      class="muted"
    >
      Besides you, these may read it: {{ proposal.see.join(', ') }}
    </p>
    <p
      v-else
      class="muted"
    >
      Only you see it.
    </p>
  </section>
</template>

<style scoped>
.proposal {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.proposal p {
  margin: 0;
}
.table {
  overflow-x: auto;
}
table {
  border-collapse: collapse;
  font-size: 0.875rem;
}
th,
td {
  padding: 0.375rem 0.625rem;
  border: 1px solid var(--p-content-border-color);
  text-align: left;
  vertical-align: top;
  min-width: 6rem;
}
th small {
  display: block;
  color: var(--p-text-muted-color);
  font-weight: 400;
}
</style>
