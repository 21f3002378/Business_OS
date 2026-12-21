<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { ref, useId } from 'vue'

import { addEnquiry } from '@/api/clientWork.js'
import SpeakButton from '@/components/common/SpeakButton.vue'
import { newRequestId } from '@/lib/forms.js'
import { useSessionStore } from '@/stores/session.js'

/** The owner pastes what a client wrote. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['added', 'back'])

const session = useSessionStore()
const nameId = useId()
const phoneId = useId()
const emailId = useId()
const textId = useId()

const name = ref('')
const phone = ref('')
const email = ref('')
const text = ref('')
const sending = ref(false)
const error = ref('')
/** One form, one enquiry: a second click sends the same mark. */
const requestId = newRequestId()

async function save() {
  if (sending.value) return
  if (!name.value.trim() || !text.value.trim()) {
    error.value = 'Write who the client is, and paste what they wrote.'
    return
  }
  sending.value = true
  error.value = ''
  try {
    const enquiry = await addEnquiry(props.companyId, {
      new_client: {
        name: name.value.trim(),
        phone: phone.value.trim() || null,
        email: email.value.trim() || null,
      },
      text: text.value.trim(),
      request_id: requestId,
    })
    emit('added', enquiry)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <form
    class="panel enquiry"
    @submit.prevent="save"
  >
    <h2>New order</h2>
    <div class="who">
      <div class="field">
        <label :for="nameId">Client</label>
        <InputText
          :id="nameId"
          v-model="name"
          maxlength="120"
          autocomplete="off"
        />
      </div>
      <div class="field">
        <label :for="phoneId">Phone (may stay empty)</label>
        <InputText
          :id="phoneId"
          v-model="phone"
          type="tel"
          maxlength="32"
          autocomplete="off"
        />
      </div>
      <div class="field">
        <label :for="emailId">Email (may stay empty)</label>
        <InputText
          :id="emailId"
          v-model="email"
          type="email"
          maxlength="254"
          autocomplete="off"
        />
      </div>
    </div>
    <small class="field-help">
      A client with the same name who is here already is not added twice.
    </small>
    <div class="field">
      <label :for="textId">What did the client write?</label>
      <Textarea
        :id="textId"
        v-model="text"
        rows="5"
        maxlength="4000"
        auto-resize
        placeholder="Paste the email or the message here."
      />
      <SpeakButton
        v-model="text"
        :is-sample="session.speechAllowed"
        :disabled="sending"
      />
    </div>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <div class="buttons">
      <Button
        type="submit"
        label="Save the enquiry"
        :loading="sending"
      />
      <Button
        type="button"
        label="Back"
        severity="secondary"
        text
        :disabled="sending"
        @click="emit('back')"
      />
    </div>
  </form>
</template>

<style scoped>
.enquiry {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  padding: 1.25rem;
}

.who {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
  gap: 1rem;
}

.who + .field-help {
  margin-top: -0.5rem;
}
</style>
