<script setup>
import Button from 'primevue/button'
import { ref, useTemplateRef } from 'vue'

import TalkInput from '@/components/talk/TalkInput.vue'
import WriteForms from '@/components/writing/WriteForms.vue'
import WrittenList from '@/components/writing/WrittenList.vue'
import { useSessionStore } from '@/stores/session.js'
import { useTalkStore } from '@/stores/talk.js'

/**
 * The owner tells what happened, in words or with a form. A sentence opens the talk, where the
 * CEO says it back as a card; nothing is saved before "Save".
 */

defineProps({
  companyId: { type: String, required: true },
})

const session = useSessionStore()
const talk = useTalkStore()
const text = ref('')
const forms = ref(false)
const list = useTemplateRef('list')

function send(words) {
  talk.outbox = words
  text.value = ''
  talk.open = true
}
</script>

<template>
  <section
    class="panel write"
    aria-labelledby="write-title"
  >
    <h2 id="write-title">
      Ask, or write down what happened
    </h2>
    <TalkInput
      v-model="text"
      :is-sample="session.speechAllowed"
      placeholder="For example: Paid 2,000 for rent yesterday"
      @send="send"
    />
    <div>
      <Button
        type="button"
        :label="forms ? 'Close the form' : 'Fill in a form instead'"
        severity="secondary"
        text
        size="small"
        :aria-expanded="forms"
        @click="forms = !forms"
      />
    </div>
    <WriteForms
      v-if="forms"
      :company-id="companyId"
      @saved="list?.load()"
    />
    <h3>Written down lately</h3>
    <WrittenList
      ref="list"
      :company-id="companyId"
    />
  </section>
</template>

<style scoped>
.write {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

h3 {
  font-size: 1rem;
}
</style>
