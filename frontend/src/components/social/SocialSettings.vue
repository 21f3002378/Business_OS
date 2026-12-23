<script setup>
import Button from 'primevue/button'
import Checkbox from 'primevue/checkbox'
import InputNumber from 'primevue/inputnumber'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import { computed, reactive, ref, useId, watch } from 'vue'

import { useSocialStore } from '@/stores/social.js'

/**
 * Settings of the Posts page: where the business posts and how often, the goal of the month,
 * the hashtags and one contact line. One main button: **Save**. Code checks every value again.
 */

const emit = defineEmits(['saved'])

const social = useSocialStore()
const id = useId()

/** As the server checks it: a "#" and 2 to 30 letters or digits; Hindi letters with their marks. */
const TAG = /^#[\p{L}\p{N}][\p{L}\p{N}\p{M}]{1,29}$/u
const SELL = 'sell_product'
const DAYS = { mon: 'Mon', tue: 'Tue', wed: 'Wed', thu: 'Thu', fri: 'Fri', sat: 'Sat', sun: 'Sun' }

const choices = computed(() => social.choices)
const bounds = computed(() => choices.value?.per_month ?? { fewest: 1, most: 12 })
const mostTags = computed(() => choices.value?.most_tags ?? 15)

const form = reactive({
  ticked: {},
  counts: {},
  goal: null,
  goalItem: null,
  tags: [],
  contact: '',
})
const newTag = ref('')
const tagProblem = ref('')
const fields = ref({})
const problem = ref('')
const saving = ref(false)
const saved = ref(false)

const usual = (count) => Math.min(Math.max(count, bounds.value.fewest), bounds.value.most)

function fill() {
  const kept = social.settings
  for (const platform of choices.value?.platforms ?? []) {
    const count = kept?.platforms?.[platform.key]
    form.ticked[platform.key] = count !== undefined
    form.counts[platform.key] = count ?? usual(4)
  }
  form.goal = kept?.goal ?? choices.value?.goals[0]?.key ?? null
  form.goalItem = kept?.goal_item_id ?? null
  form.tags = [...(kept?.tags ?? [])]
  form.contact = kept?.contact_line ?? ''
}
watch(() => [social.settings, social.choices], fill, { immediate: true })

const products = computed(() => social.material?.products ?? [])
watch(
  () => form.goal,
  (goal) => {
    if (goal === SELL && !social.material) social.loadMaterial().catch(() => {})
  },
  { immediate: true },
)

const usualText = (platform) =>
  `${platform.usual_days.map((day) => DAYS[day] ?? day).join(', ')} at ${platform.usual_time}`

const anyTicked = computed(() => Object.values(form.ticked).some(Boolean))

function addTag() {
  tagProblem.value = ''
  let tag = newTag.value.trim().replace(/\s+/g, '')
  if (!tag) return
  if (!tag.startsWith('#')) tag = `#${tag}`
  if (!TAG.test(tag)) {
    tagProblem.value = 'A hashtag is # and 2 to 30 letters or numbers, with no space.'
    return
  }
  if (form.tags.some((each) => each.toLowerCase() === tag.toLowerCase())) {
    tagProblem.value = 'This hashtag is in the list already.'
    return
  }
  if (form.tags.length >= mostTags.value) {
    tagProblem.value = `At most ${mostTags.value} hashtags.`
    return
  }
  form.tags.push(tag)
  newTag.value = ''
}

const dropTag = (tag) => {
  form.tags = form.tags.filter((each) => each !== tag)
}

async function save() {
  problem.value = ''
  fields.value = {}
  saved.value = false
  if (!anyTicked.value) {
    fields.value = { platforms: 'Tick at least one place where you post.' }
    return
  }
  const first = !social.hasSettings
  saving.value = true
  try {
    await social.save({
      platforms: Object.fromEntries(
        Object.keys(form.ticked)
          .filter((key) => form.ticked[key])
          .map((key) => [key, form.counts[key]]),
      ),
      goal: form.goal,
      goal_item_id: form.goal === SELL ? form.goalItem : null,
      tags: form.tags,
      contact_line: form.contact.trim(),
    })
    saved.value = true
    emit('saved', { first })
  } catch (error) {
    const found = {}
    for (const each of error.fields ?? []) found[each.field] ??= each.message
    fields.value = found
    if (!Object.keys(found).length) problem.value = error.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form
    v-if="choices"
    class="social-settings"
    @submit.prevent="save"
  >
    <fieldset>
      <legend>Where you post</legend>
      <div
        v-for="platform in choices.platforms"
        :key="platform.key"
        class="platform"
      >
        <span class="tick">
          <Checkbox
            v-model="form.ticked[platform.key]"
            binary
            :input-id="`${id}-${platform.key}`"
          />
          <label :for="`${id}-${platform.key}`">
            <strong>{{ platform.name }}</strong>
            <small class="muted">Usually {{ usualText(platform) }}</small>
          </label>
        </span>
        <label
          v-if="form.ticked[platform.key]"
          class="count"
        >
          <InputNumber
            v-model="form.counts[platform.key]"
            :aria-label="`Posts a month on ${platform.name}`"
            :min="bounds.fewest"
            :max="bounds.most"
            show-buttons
            button-layout="horizontal"
            size="small"
            input-class="how-many"
          />
          <span class="muted">posts a month</span>
        </label>
      </div>
      <small
        v-if="fields.platforms"
        class="error"
        role="alert"
      >{{ fields.platforms }}</small>
    </fieldset>

    <label class="field">
      <span>The goal of this month</span>
      <Select
        v-model="form.goal"
        :options="choices.goals"
        option-label="label"
        option-value="key"
        aria-label="The goal of this month"
        fluid
      />
      <small
        v-if="fields.goal"
        class="error"
        role="alert"
      >{{ fields.goal }}</small>
    </label>

    <label
      v-if="form.goal === 'sell_product' && products.length"
      class="field"
    >
      <span>Which product</span>
      <Select
        v-model="form.goalItem"
        :options="products"
        option-label="title"
        option-value="id"
        placeholder="Any of your products"
        aria-label="Which product"
        show-clear
        fluid
      />
    </label>

    <div class="field">
      <span :id="`${id}-tags`">Your hashtags</span>
      <small class="muted">
        Posts use only these. Up to {{ mostTags }}.
      </small>
      <ul
        v-if="form.tags.length"
        class="tags"
        :aria-labelledby="`${id}-tags`"
      >
        <li
          v-for="tag in form.tags"
          :key="tag"
          data-own-words
        >
          {{ tag }}
          <button
            type="button"
            :aria-label="`Take away ${tag}`"
            @click="dropTag(tag)"
          >
            ×
          </button>
        </li>
      </ul>
      <div class="add-tag">
        <InputText
          v-model="newTag"
          placeholder="#handmade"
          aria-label="A new hashtag"
          maxlength="31"
          :disabled="form.tags.length >= mostTags"
          @keydown.enter.prevent="addTag"
        />
        <Button
          type="button"
          label="Add"
          severity="secondary"
          outlined
          :disabled="!newTag.trim() || form.tags.length >= mostTags"
          @click="addTag"
        />
      </div>
      <small
        v-if="tagProblem || fields.tags"
        class="error"
        role="alert"
      >{{ tagProblem || fields.tags }}</small>
    </div>

    <label class="field">
      <span>Your contact line</span>
      <small class="muted">
        One line at the end of a post, for example “Message us on WhatsApp”.
      </small>
      <InputText
        v-model="form.contact"
        :maxlength="choices.most_contact_chars"
        aria-label="Your contact line"
        fluid
      />
      <small
        v-if="fields.contact_line"
        class="error"
        role="alert"
      >{{ fields.contact_line }}</small>
    </label>

    <Message
      v-if="problem"
      severity="error"
      :closable="false"
    >
      {{ problem }}
    </Message>
    <div class="actions">
      <Button
        type="submit"
        label="Save"
        :loading="saving"
      />
      <span
        v-if="saved"
        class="muted"
        role="status"
      >Saved.</span>
    </div>
  </form>
</template>

<style scoped>
.social-settings {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}
fieldset {
  margin: 0;
  padding: 0;
  border: 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
legend,
.field > span:first-child {
  font-weight: 600;
  margin-bottom: 0.25rem;
}
.platform {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--p-content-border-color, #eee);
}
.tick {
  display: flex;
  align-items: center;
  gap: 0.6rem;
}
.tick label {
  display: flex;
  flex-direction: column;
  cursor: pointer;
}
.count {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.count :deep(.how-many) {
  width: 3rem;
  text-align: center;
}
.field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}
.tags {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.tags li {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  padding: 0.2rem 0.3rem 0.2rem 0.7rem;
  border-radius: 1rem;
  background: var(--p-surface-100, #f1f1f1);
}
.tags button {
  border: 0;
  background: none;
  cursor: pointer;
  font: inherit;
  padding: 0 0.35rem;
  border-radius: 1rem;
}
.add-tag {
  display: flex;
  gap: 0.5rem;
}
.add-tag :deep(input) {
  flex: 1;
  min-width: 0;
}
.error {
  color: var(--p-red-600, #c0392b);
}
.actions {
  display: flex;
  align-items: center;
  gap: 1rem;
}
</style>
