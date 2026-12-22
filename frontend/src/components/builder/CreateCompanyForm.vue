<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, onMounted, reactive, ref } from 'vue'

import { createCompany, listTemplates } from '@/api/companies.js'
import { useSessionStore } from '@/stores/session.js'

const emit = defineEmits({
  /** @param {import('@/api/companies.js').Company} company */
  created: (company) => Boolean(company),
})

const session = useSessionStore()

/** @type {import('vue').Ref<import('@/api/companies.js').Template[]>} */
const templates = ref([])
const loadingTemplates = ref(true)
const templatesError = ref('')

const form = reactive({ name: '', templateKey: null, isSample: false })
/** Messages per field, keyed by the API's field names. */
const fieldErrors = ref({})
const formError = ref('')
const saving = ref(false)

const selectedTemplate = computed(
  () => templates.value.find((t) => t.key === form.templateKey) ?? null,
)

onMounted(async () => {
  try {
    templates.value = await listTemplates()
    if (templates.value.length === 1) form.templateKey = templates.value[0].key
  } catch (error) {
    templatesError.value = error.message
  } finally {
    loadingTemplates.value = false
  }
})

function validate() {
  const errors = {}
  if (!form.name.trim()) errors.name = 'Enter a name for your company.'
  if (!form.templateKey) errors.template_key = 'Choose the template closest to your business.'
  fieldErrors.value = errors
  return Object.keys(errors).length === 0
}

async function submit() {
  formError.value = ''
  if (!validate()) return
  saving.value = true
  try {
    const company = await createCompany({
      name: form.name.trim(),
      templateKey: form.templateKey,
      isSample: form.isSample,
    })
    session.addCompany(company)
    emit('created', company)
  } catch (error) {
    fieldErrors.value = Object.fromEntries((error.fields ?? []).map((f) => [f.field, f.message]))
    formError.value = error.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form
    class="form"
    novalidate
    @submit.prevent="submit"
  >
    <Message
      v-if="templatesError"
      severity="error"
    >
      {{ templatesError }}
    </Message>
    <Message
      v-if="formError"
      severity="error"
    >
      {{ formError }}
    </Message>

    <div class="field">
      <label for="company-name">Company name</label>
      <InputText
        id="company-name"
        v-model="form.name"
        maxlength="120"
        autocomplete="organization"
        :invalid="Boolean(fieldErrors.name)"
        fluid
      />
      <Message
        v-if="fieldErrors.name"
        severity="error"
        size="small"
        variant="simple"
      >
        {{ fieldErrors.name }}
      </Message>
    </div>

    <div class="field">
      <label for="company-template">Type of business</label>
      <Select
        v-model="form.templateKey"
        input-id="company-template"
        :options="templates"
        option-label="name"
        option-value="key"
        placeholder="Choose a template"
        :loading="loadingTemplates"
        :invalid="Boolean(fieldErrors.template_key)"
        fluid
      />
      <p
        v-if="selectedTemplate"
        class="field-help"
      >
        {{ selectedTemplate.description }}
      </p>
      <Message
        v-if="fieldErrors.template_key"
        severity="error"
        size="small"
        variant="simple"
      >
        {{ fieldErrors.template_key }}
      </Message>
    </div>

    <div class="check-field">
      <Checkbox
        v-model="form.isSample"
        input-id="company-sample"
        binary
      />
      <label for="company-sample">
        Sample company with made-up data
        <span class="field-help">
          Try BusinessOS without your real data. You can add your real company later.
        </span>
      </label>
    </div>

    <div>
      <Button
        type="submit"
        label="Create company"
        :loading="saving"
      />
    </div>
  </form>
</template>
