<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Tag from 'primevue/tag'
import { computed, reactive, watch } from 'vue'

/**
 * The company's own checklist (S47-03, S47-10): its title and the points the AI reads in a
 * note. A point the app checks itself is shown locked ("Checked by the app"): it is never
 * changed or taken away. Emits `save` with the values; the panel sends them.
 */

const props = defineProps({
  /** @type {import('vue').PropType<import('@/api/definitions.js').OneList>} */
  list: { type: Object, required: true },
  saving: { type: Boolean, default: false },
})

const emit = defineEmits(['save'])

const form = reactive({ title: '', items: [] })
let made = 0

function fill() {
  const locked = new Set(props.list.locked)
  form.title = props.list.body.title ?? ''
  form.items = (props.list.body.items ?? []).map((item) => ({
    row: item.key,
    key: item.key,
    text: item.text,
    locked: locked.has(item.key),
  }))
}
watch(() => props.list, fill, { immediate: true })

const bounds = computed(() => props.list.bounds)
const fields = computed(() => props.list.fields)
const most = computed(() => bounds.value.points?.[1] ?? 20)
const fewest = computed(() => bounds.value.points?.[0] ?? 1)

function add() {
  made += 1
  form.items.push({ row: `new-${made}`, key: null, text: '', locked: false })
}

const drop = (row) => (form.items = form.items.filter((each) => each.row !== row))

function save() {
  emit('save', {
    title: form.title.trim(),
    items: form.items.map((item) => ({
      ...(item.key ? { key: item.key } : {}),
      text: item.locked ? item.text : item.text.trim(),
    })),
  })
}

const ready = computed(
  () =>
    form.title.trim() &&
    form.items.length >= fewest.value &&
    form.items.every((item) => item.text.trim()),
)
</script>

<template>
  <form
    class="list-editor"
    @submit.prevent="save"
  >
    <label class="field">
      <span>{{ fields.title ?? 'Title' }}</span>
      <InputText
        v-model="form.title"
        :maxlength="bounds.title"
        fluid
      />
    </label>

    <ol class="rows">
      <li
        v-for="(item, number) in form.items"
        :key="item.row"
        class="row"
      >
        <template v-if="item.locked">
          <span
            class="locked-text"
            data-own-words
          >{{ item.text }}</span>
          <Tag
            :value="list.locked_label"
            severity="secondary"
            class="one-line"
          />
        </template>
        <template v-else>
          <InputText
            v-model="item.text"
            :maxlength="bounds.point"
            :aria-label="`${fields.point ?? 'Point'} ${number + 1}`"
            class="grow"
          />
          <Button
            label="Take away"
            text
            size="small"
            severity="secondary"
            class="one-line"
            :aria-label="`Take away point ${number + 1}`"
            @click="drop(item.row)"
          />
        </template>
      </li>
    </ol>

    <Button
      v-if="form.items.length < most"
      label="Add a point"
      text
      size="small"
      class="add"
      @click="add"
    />

    <div class="buttons">
      <Button
        type="submit"
        label="Save"
        :loading="saving"
        :disabled="!ready || saving"
      />
    </div>
  </form>
</template>

<style scoped>
.list-editor {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.rows {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  list-style: none;
}

.row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  min-height: 2.5rem;
}

.grow,
.locked-text {
  flex: 1 1 auto;
  min-width: 0;
}

.field > span {
  font-size: 0.875rem;
  font-weight: 500;
}

.one-line {
  /* The tag and "Take away" keep their one line; the point's text wraps */
  flex-shrink: 0;
  white-space: nowrap;
}

.add {
  align-self: flex-start;
}
</style>
