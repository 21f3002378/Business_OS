<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { deleteEverything, exportUrl } from '@/api/companies.js'
import { useSessionStore } from '@/stores/session.js'

/** What happens with the data: take it all with you, or have it all deleted. Owner only. */

const props = defineProps({
  companyId: { type: String, required: true },
  name: { type: String, required: true },
})

const session = useSessionStore()
const router = useRouter()

const confirming = ref(false)
const typed = ref('')
const sending = ref(false)
const error = ref('')

async function wipe() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  try {
    await deleteEverything(props.companyId, typed.value)
    await router.push({ name: 'home' })
    await session.load()
  } catch (e) {
    error.value = e.message
    sending.value = false
  }
}
</script>

<template>
  <section class="my-data">
    <h2>What happens with my data</h2>
    <p class="muted">
      It is only yours. You can take all of it with you, or have it all deleted.
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <a
      class="download"
      :href="exportUrl(companyId)"
      download
    >Download everything (zip of spreadsheets)</a>
    <template v-if="confirming">
      <p>
        This deletes everything of {{ name }}: stock, sales, people, work and talks. It cannot be
        undone. Type the name of the company to go on.
      </p>
      <InputText
        v-model="typed"
        :placeholder="name"
        aria-label="Name of the company"
      />
      <div class="buttons">
        <Button
          label="Delete everything"
          severity="danger"
          size="small"
          :disabled="typed !== name"
          :loading="sending"
          @click="wipe"
        />
        <Button
          label="Back"
          severity="secondary"
          text
          size="small"
          :disabled="sending"
          @click="confirming = false"
        />
      </div>
    </template>
    <Button
      v-else
      label="Delete all my data"
      severity="danger"
      outlined
      size="small"
      class="start"
      @click="confirming = true"
    />
  </section>
</template>

<style scoped>
.my-data {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-top: 1.5rem;
}

.start,
.download {
  align-self: flex-start;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
