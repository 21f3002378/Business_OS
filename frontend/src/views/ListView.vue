<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import Textarea from 'primevue/textarea'
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import * as listsApi from '@/api/lists.js'
import LoadError from '@/components/common/LoadError.vue'
import { fromForm, shownValue, toCsv, toForm } from '@/lib/listValues.js'
import { useOrgStore } from '@/stores/org.js'
import { useOverviewStore } from '@/stores/overview.js'
import { useSessionStore } from '@/stores/session.js'

/** One list: its lines, a form to add or change one, a search and a CSV file. */

const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const org = useOrgStore()
const overview = useOverviewStore()

const list = ref(null)
const contacts = ref([])
const failed = ref('')
const error = ref('')
const search = ref('')
/** null: no form; '': a new line; else the id of the line that is changed */
const editing = ref(null)
const form = ref({})
const busy = ref(false)
/** What the owner has to press a second time: 'list' or the id of a line */
const sure = ref(null)
const changing = ref(false)
const words = ref('')
const asked = ref(false)

const listId = computed(() => String(route.params.listId ?? ''))
const currency = computed(() => overview.data?.currency ?? 'INR')
const members = computed(() => org.graph?.members ?? [])
const names = computed(() =>
  Object.fromEntries([
    ...contacts.value.map((c) => [c.id, c.name]),
    ...members.value.map((m) => [m.id, m.display_name]),
  ]),
)
const rows = computed(() => {
  const all = list.value?.rows ?? []
  const wanted = search.value.trim().toLocaleLowerCase()
  if (!wanted) return all
  return all.filter((row) =>
    list.value.fields.some((field) =>
      shownValue(field, row.data[field.key], names.value, currency.value)
        .toLocaleLowerCase()
        .includes(wanted),
    ),
  )
})

const choicesOf = (field) =>
  field.kind === 'link_contact'
    ? contacts.value.map((c) => ({ value: c.id, label: c.name }))
    : members.value.map((m) => ({ value: m.id, label: m.display_name }))

async function load() {
  const companyId = session.currentCompanyId
  if (!companyId || !listId.value) return
  failed.value = ''
  try {
    const found = await listsApi.getList(companyId, listId.value)
    if (companyId !== session.currentCompanyId) return
    list.value = found
    org.load(companyId)
    if (found.fields.some((field) => field.kind === 'link_contact')) {
      contacts.value = (await listsApi.getContactChoices(companyId)).contacts
    }
  } catch (e) {
    failed.value = e.message
  }
}
watch([() => session.currentCompanyId, listId], load, { immediate: true })

function edit(row = null) {
  error.value = ''
  sure.value = null
  editing.value = row ? row.id : ''
  form.value = Object.fromEntries(
    list.value.fields.map((field) => [field.key, toForm(field, row?.data[field.key])]),
  )
}

async function save() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  const data = Object.fromEntries(
    list.value.fields.map((field) => [field.key, fromForm(field, form.value[field.key])]),
  )
  try {
    if (editing.value) {
      await listsApi.changeRow(session.currentCompanyId, listId.value, editing.value, data)
    } else {
      await listsApi.addRow(session.currentCompanyId, listId.value, data)
    }
    editing.value = null
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function putAway(row) {
  if (sure.value !== row.id) {
    sure.value = row.id
    return
  }
  error.value = ''
  try {
    await listsApi.archiveRow(session.currentCompanyId, listId.value, row.id)
    sure.value = null
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function putListAway() {
  if (sure.value !== 'list') {
    sure.value = 'list'
    return
  }
  error.value = ''
  try {
    await listsApi.archiveList(session.currentCompanyId, listId.value)
    router.push('/lists')
  } catch (e) {
    error.value = e.message
  }
}

async function askChange() {
  if (busy.value || words.value.trim().length < 3) return
  busy.value = true
  error.value = ''
  try {
    await listsApi.askForList(session.currentCompanyId, words.value.trim(), listId.value)
    words.value = ''
    changing.value = false
    asked.value = true
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

function download() {
  const csv = toCsv(list.value.fields, list.value.rows, names.value, currency.value)
  const url = URL.createObjectURL(new Blob(['﻿', csv], { type: 'text/csv' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `${list.value.name}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
</script>

<template>
  <section class="page page-narrow one-list">
    <RouterLink
      to="/lists"
      class="link-button back"
    >
      All lists
    </RouterLink>

    <LoadError
      v-if="failed"
      :message="failed"
      @retry="load"
    />
    <p
      v-else-if="!list"
      class="muted"
    >
      Loading the list...
    </p>
    <template v-else>
      <header>
        <h1 data-own-words>
          {{ list.name }}
        </h1>
        <p
          v-if="list.purpose"
          class="muted"
          data-own-words
        >
          {{ list.purpose }}
        </p>
      </header>

      <Message
        v-if="error"
        severity="error"
      >
        {{ error }}
      </Message>
      <Message
        v-if="asked"
        severity="success"
      >
        The change is being prepared. You will see it on Home, and nothing changes before your yes.
      </Message>

      <form
        v-if="editing !== null"
        class="panel form"
        data-form="row"
        @submit.prevent="save"
      >
        <label
          v-for="field in list.fields"
          :key="field.key"
        >
          <span data-own-words>{{ field.label }}</span>
          <textarea
            v-if="field.kind === 'long_text'"
            v-model="form[field.key]"
            rows="3"
            maxlength="2000"
          />
          <select
            v-else-if="field.kind === 'choice'"
            v-model="form[field.key]"
          >
            <option value="" />
            <option
              v-for="option in field.options"
              :key="option"
              :value="option"
            >
              {{ option }}
            </option>
          </select>
          <select
            v-else-if="field.kind === 'yes_no'"
            v-model="form[field.key]"
          >
            <option value="" />
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
          <select
            v-else-if="field.kind.startsWith('link_')"
            v-model="form[field.key]"
          >
            <option value="" />
            <option
              v-for="choice in choicesOf(field)"
              :key="choice.value"
              :value="choice.value"
            >
              {{ choice.label }}
            </option>
          </select>
          <input
            v-else-if="field.kind === 'date'"
            v-model="form[field.key]"
            type="date"
          >
          <input
            v-else
            v-model="form[field.key]"
            :inputmode="field.kind === 'number' || field.kind === 'money' ? 'decimal' : undefined"
            :type="field.kind === 'phone' ? 'tel' : 'text'"
          >
        </label>
        <div class="buttons">
          <Button
            type="submit"
            label="Save"
            :loading="busy"
          />
          <Button
            type="button"
            label="Back"
            severity="secondary"
            text
            @click="editing = null"
          />
        </div>
      </form>

      <template v-else>
        <div class="buttons">
          <Button
            v-if="list.may_change"
            label="Add a line"
            @click="edit()"
          />
          <Button
            v-if="list.rows.length"
            label="Download as a file"
            severity="secondary"
            outlined
            @click="download"
          />
        </div>
        <input
          v-if="list.rows.length"
          v-model="search"
          class="search"
          type="search"
          aria-label="Search the list"
          placeholder="Search the list"
        >
        <p
          v-if="!list.rows.length"
          class="muted"
        >
          There is no line yet.
        </p>
        <p
          v-else-if="!rows.length"
          class="muted"
        >
          Nothing was found.
        </p>
        <ul class="rows">
          <li
            v-for="row in rows"
            :key="row.id"
            class="panel"
          >
            <dl>
              <template
                v-for="field in list.fields"
                :key="field.key"
              >
                <template v-if="shownValue(field, row.data[field.key], names, currency)">
                  <dt data-own-words>
                    {{ field.label }}
                  </dt>
                  <dd data-own-words>
                    {{ shownValue(field, row.data[field.key], names, currency) }}
                  </dd>
                </template>
              </template>
            </dl>
            <div
              v-if="list.may_change"
              class="row-buttons"
            >
              <button
                type="button"
                class="link-button"
                @click="edit(row)"
              >
                Change
              </button>
              <button
                type="button"
                class="link-button"
                @click="putAway(row)"
              >
                {{ sure === row.id ? 'Yes, put it away' : 'Put away' }}
              </button>
            </div>
          </li>
        </ul>

        <div
          v-if="session.isOwner"
          class="owner"
        >
          <form
            v-if="changing"
            class="form"
            @submit.prevent="askChange"
          >
            <label for="list-change">What should be different?</label>
            <Textarea
              id="list-change"
              v-model="words"
              rows="2"
              maxlength="1000"
              auto-resize
              placeholder="Add the city"
            />
            <div class="buttons">
              <Button
                type="submit"
                label="Ask for it"
                :loading="busy"
              />
              <Button
                type="button"
                label="Back"
                severity="secondary"
                text
                @click="changing = false"
              />
            </div>
          </form>
          <template v-else>
            <button
              type="button"
              class="link-button"
              @click="changing = true"
            >
              Change the fields
            </button>
            <button
              type="button"
              class="link-button"
              @click="putListAway"
            >
              {{ sure === 'list' ? 'Yes, put this list away' : 'Put this list away' }}
            </button>
          </template>
        </div>
      </template>
    </template>
  </section>
</template>

<style scoped>
.one-list {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  box-sizing: border-box;
  width: 100%;
}
.back {
  align-self: flex-start;
}
header h1,
header p {
  margin: 0;
}
.form {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.form.panel {
  padding: 1rem;
}
.form label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  font-weight: 600;
}
.form input,
.form select,
.form textarea:not(.p-textarea),
.search {
  box-sizing: border-box;
  width: 100%;
  padding: 0.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 8px;
  background: var(--p-content-background);
  font: inherit;
  font-weight: 400;
}
.buttons,
.row-buttons,
.owner {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem 1rem;
}
.rows {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}
.rows li {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 0.75rem 1rem;
}
dl {
  display: grid;
  grid-template-columns: minmax(6rem, auto) 1fr;
  gap: 0.25rem 0.75rem;
  margin: 0;
}
dt {
  color: var(--p-text-muted-color);
}
dd {
  margin: 0;
  overflow-wrap: anywhere;
}
</style>
