<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import Textarea from 'primevue/textarea'
import { onMounted, ref } from 'vue'

import { addSupport, listCustomers, listSupport, markSupport } from '@/api/clientWork.js'
import CopyText from '@/components/common/CopyText.vue'
import { formatDay } from '@/lib/format.js'

/**
 * One box for any message of a client (S33-04). Code decides who gets it: the Delivery manager
 * for an answer to the finished work, the Receptionist for an answer to her questions, and the
 * Support agent for the rest. A complaint or a refund wish is for the owner to read.
 */

const props = defineProps({ companyId: { type: String, required: true } })

const SORTS = {
  question: 'A question',
  change_wish: 'A wish for a change',
  complaint: 'A complaint',
  refund: 'A refund wish',
  new_order: 'A new order',
  thanks: 'Thanks',
}
const WENT = {
  delivery: 'This is the answer to the finished work. The Delivery manager reads it.',
  order: 'This is the answer to the questions of the Receptionist. She reads it.',
  support: 'The Support agent reads it.',
}

const customers = ref([])
const client = ref(null)
const text = ref('')
const items = ref([])
const open = ref(false)
const sending = ref(false)
const told = ref('')
const error = ref('')

onMounted(async () => {
  try {
    const [people, found] = await Promise.all([
      listCustomers(props.companyId),
      listSupport(props.companyId),
    ])
    customers.value = people.contacts
    items.value = found.items
  } catch (e) {
    error.value = e.message
  }
})

async function reload() {
  items.value = (await listSupport(props.companyId)).items
}

async function send() {
  if (sending.value || !client.value || !text.value.trim()) return
  sending.value = true
  error.value = ''
  told.value = ''
  try {
    const routed = await addSupport(props.companyId, client.value, text.value.trim())
    told.value = WENT[routed.to]
    text.value = ''
    await reload()
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

async function mark(item, state) {
  try {
    items.value = (await markSupport(props.companyId, item.id, state)).items
  } catch (e) {
    error.value = e.message
  }
}

const shown = (item) => item.state !== 'done'
</script>

<template>
  <section
    class="support"
    aria-label="A message from a client"
  >
    <button
      v-if="!open"
      type="button"
      class="link-button"
      @click="open = true"
    >
      Paste a message from a client
    </button>
    <div
      v-else
      class="paste"
    >
      <label for="support-client">Who wrote?</label>
      <Select
        v-model="client"
        input-id="support-client"
        :options="customers"
        option-label="name"
        option-value="id"
        placeholder="Choose the client"
      />
      <label for="support-text">What did the client write?</label>
      <Textarea
        id="support-text"
        v-model="text"
        rows="4"
        maxlength="12000"
        auto-resize
      />
      <div class="buttons">
        <Button
          label="Give it to the right person"
          size="small"
          :loading="sending"
          :disabled="sending || !client || !text.trim()"
          @click="send"
        />
        <Button
          label="Close"
          size="small"
          severity="secondary"
          outlined
          @click="open = false"
        />
      </div>
    </div>

    <Message
      v-if="told"
      severity="success"
    >
      {{ told }}
    </Message>

    <ul
      v-if="items.some(shown)"
      class="items"
    >
      <li
        v-for="item in items.filter(shown)"
        :key="item.id"
      >
        <header>
          <strong>{{ item.client }}</strong>
          <small class="muted">{{ formatDay(item.written_on) }}</small>
          <Tag
            v-if="item.sorted_as"
            :value="SORTS[item.sorted_as] ?? item.sorted_as"
            :severity="['complaint', 'refund'].includes(item.sorted_as) ? 'danger' : 'secondary'"
          />
        </header>
        <blockquote>{{ item.text }}</blockquote>
        <template v-if="item.answer">
          <p class="muted">
            An answer that you can send:
          </p>
          <CopyText
            :text="item.answer"
            :what="`the answer for ${item.client}`"
            :then="`Now send it to ${item.client}.`"
          />
          <Button
            v-if="item.state === 'answered'"
            label="I sent it"
            size="small"
            @click="mark(item, 'sent')"
          />
        </template>
        <template v-else-if="item.for_the_owner">
          <Message
            :severity="['complaint', 'refund'].includes(item.sorted_as) ? 'warn' : 'info'"
          >
            {{
              item.not_known
                ? 'The records do not answer this. Please answer it yourself.'
                : 'Please read this yourself. The AI wrote no answer.'
            }}
          </Message>
          <Button
            label="Done"
            size="small"
            severity="secondary"
            outlined
            @click="mark(item, 'done')"
          />
        </template>
        <p
          v-else
          class="muted"
        >
          The Support agent is reading it.
        </p>
        <Button
          v-if="item.state === 'sent'"
          label="Done"
          size="small"
          severity="secondary"
          outlined
          @click="mark(item, 'done')"
        />
      </li>
    </ul>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
  </section>
</template>

<style scoped>
.support {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.paste,
.items li {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.items {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.items li {
  padding: 0.75rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 0.5rem;
}

header,
.buttons {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 0.75rem;
}

blockquote {
  margin: 0;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--p-content-border-color);
  background: var(--p-surface-50);
  overflow-wrap: anywhere;
  white-space: pre-line;
}
</style>
