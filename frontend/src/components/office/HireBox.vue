<script setup>
import Button from 'primevue/button'
import Card from 'primevue/card'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, ref, useId, watch } from 'vue'

import { askToHire } from '@/api/hiring.js'
import LoadError from '@/components/common/LoadError.vue'
import SpeakButton from '@/components/common/SpeakButton.vue'
import { useHiringStore } from '@/stores/hiring.js'
import { useOrgStore } from '@/stores/org.js'
import { useSessionStore } from '@/stores/session.js'

/** The owner says in one sentence whom they need. The head of the company does the rest. */

const props = defineProps({
  companyId: { type: String, required: true },
})

const emit = defineEmits(['asked'])

const hiring = useHiringStore()
const org = useOrgStore()
const session = useSessionStore()
const wishId = useId()

const wish = ref('')
const sending = ref(false)
const error = ref('')

const load = () => hiring.load(props.companyId)
watch(
  () => props.companyId,
  () => {
    wish.value = ''
    error.value = ''
    load()
  },
  { immediate: true },
)

const who = computed(() => org.membersById.get(hiring.data?.member_id)?.display_name ?? 'your CEO')

async function send() {
  // A double click arrives before the button is drawn as busy
  if (sending.value) return
  if (wish.value.trim().length < 3) {
    error.value = 'Write in a few words whom you need.'
    return
  }
  sending.value = true
  error.value = ''
  const companyId = props.companyId
  try {
    const task = await askToHire(companyId, wish.value.trim())
    if (companyId !== props.companyId) return
    wish.value = ''
    emit('asked', task)
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <LoadError
    v-if="hiring.error"
    :message="hiring.error.message"
    @retry="load"
  />
  <p
    v-else-if="hiring.data && !hiring.data.can_hire"
    class="muted"
  >
    This company was made before you could hire with BusinessOS. In a new company you can.
  </p>
  <Card v-else-if="hiring.data">
    <template #title>
      <h2>Hire an AI employee</h2>
    </template>
    <template #content>
      <form
        class="field"
        @submit.prevent="send"
      >
        <label :for="wishId">Whom do you need?</label>
        <Textarea
          :id="wishId"
          v-model="wish"
          rows="2"
          maxlength="500"
          auto-resize
        />
        <SpeakButton
          v-model="wish"
          :is-sample="session.speechAllowed"
          :disabled="sending"
          :longest="500"
        />
        <small class="field-help">
          One sentence is enough, for example: “I need someone who reminds customers to pay, every
          Monday”. {{ who }} writes the job description and asks you before anyone is hired.
        </small>
        <Message
          v-if="error"
          severity="error"
        >
          {{ error }}
        </Message>
        <div>
          <Button
            type="submit"
            :label="`Ask ${who}`"
            :loading="sending"
          />
        </div>
      </form>
      <details>
        <summary>What you can hire somebody for</summary>
        <ul>
          <li
            v-for="offer in hiring.data.offers"
            :key="offer"
          >
            {{ offer }}
          </li>
        </ul>
      </details>
    </template>
  </Card>
</template>

<style scoped>
details {
  margin-top: 1rem;
}

summary {
  color: var(--p-primary-color);
  font-weight: 500;
  cursor: pointer;
}

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}
</style>
