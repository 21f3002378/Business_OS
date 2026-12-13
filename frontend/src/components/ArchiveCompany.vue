<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { archiveCompany } from '@/api/companies.js'
import { useSessionStore } from '@/stores/session.js'

/** Put a company away that the owner does not use any more. Owner only. */

const props = defineProps({
  companyId: { type: String, required: true },
  name: { type: String, required: true },
})

const session = useSessionStore()
const router = useRouter()

const confirming = ref(false)
const sending = ref(false)
const error = ref('')

async function archive() {
  if (sending.value) return
  sending.value = true
  error.value = ''
  try {
    await archiveCompany(props.companyId)
    // This page is gone as soon as another company is on screen
    await router.push({ name: 'overview' })
    await session.load()
  } catch (e) {
    error.value = e.message
    sending.value = false
  }
}
</script>

<template>
  <section class="archive">
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <template v-if="confirming">
      <p>
        Archive {{ name }}? It disappears from your list and its AI employees stop working.
        Nothing is deleted, and you can bring it back under "Add company".
      </p>
      <div class="buttons">
        <Button
          label="Yes, archive it"
          size="small"
          :loading="sending"
          @click="archive"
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
      label="Archive this company"
      severity="secondary"
      outlined
      size="small"
      class="start"
      @click="confirming = true"
    />
  </section>
</template>

<style scoped>
.archive {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin-top: 1.5rem;
}

.start {
  align-self: flex-start;
}

.buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}
</style>
