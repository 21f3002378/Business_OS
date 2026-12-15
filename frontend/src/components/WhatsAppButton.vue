<script setup>
import { ref, watch } from 'vue'

import { api } from '@/api/client.js'
import { whatsappLink } from '@/lib/whatsapp.js'
import { useSessionStore } from '@/stores/session.js'

/**
 * Opens WhatsApp with the text filled in. Only the owner sees the number; the app sends nothing.
 * Without a clear number there is no button, and it says so.
 */

const props = defineProps({
  contactId: { type: String, required: true },
  name: { type: String, required: true },
  text: { type: String, required: true },
})

const session = useSessionStore()
const state = ref('loading') // loading | ready | missing | hidden
const phone = ref(null)

watch(
  () => [props.contactId, session.currentCompanyId],
  async () => {
    if (!session.isOwner) {
      state.value = 'hidden'
      return
    }
    state.value = 'loading'
    try {
      const found = await api.get(
        `/companies/${encodeURIComponent(session.currentCompanyId)}/contacts/${encodeURIComponent(props.contactId)}`,
      )
      phone.value = found.phone
      state.value = whatsappLink(found.phone, '') ? 'ready' : 'missing'
    } catch {
      state.value = 'hidden'
    }
  },
  { immediate: true },
)
</script>

<template>
  <a
    v-if="state === 'ready'"
    class="link-button"
    :href="whatsappLink(phone, text)"
    target="_blank"
    rel="noopener noreferrer"
    :aria-label="`Open WhatsApp with the text for ${name}`"
  >
    Send with WhatsApp
  </a>
  <small
    v-else-if="state === 'missing'"
    class="muted"
  >
    The phone number of {{ name }} is missing or not clear, so there is no WhatsApp button.
  </small>
</template>
