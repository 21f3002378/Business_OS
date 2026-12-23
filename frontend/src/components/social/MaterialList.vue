<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { computed, onMounted, reactive, ref } from 'vue'

import LoadError from '@/components/common/LoadError.vue'
import PostPicture from '@/components/social/PostPicture.vue'
import { useSocialStore } from '@/stores/social.js'

/**
 * **What Zoya may use**: finished work with its switch **May be posted** (a client's work stays
 * off until the owner has the client's OK), short clips, and products with **Add photos** and
 * "About this product". Zoya never sees what is switched off.
 */

const social = useSocialStore()
const companyId = computed(() => social.companyId)

const problem = ref('')
const busy = reactive({})
const abouts = reactive({})
const notes = reactive({})

async function load() {
  problem.value = ''
  try {
    const found = await social.loadMaterial()
    for (const row of found.products) abouts[row.id] = row.about
  } catch (error) {
    problem.value = error.message
  }
}
onMounted(load)

const material = computed(() => social.material)
const nothing = computed(
  () =>
    material.value &&
    !material.value.work.length &&
    !material.value.clips.length &&
    !material.value.products.length,
)
const mostAbout = computed(() => social.choices?.most_about_chars ?? 200)

async function toggle(row, value) {
  busy[row.id] = true
  notes[row.id] = ''
  try {
    await social.mayPost(row.id, value)
  } catch (error) {
    notes[row.id] = error.message
  } finally {
    busy[row.id] = false
  }
}

async function saveAbout(row) {
  busy[row.id] = true
  notes[row.id] = ''
  try {
    abouts[row.id] = await social.about(row.id, (abouts[row.id] ?? '').trim())
    notes[row.id] = 'Saved.'
  } catch (error) {
    notes[row.id] = error.fields?.[0]?.message ?? error.message
  } finally {
    busy[row.id] = false
  }
}

async function addPhotos(row, event) {
  const files = [...event.target.files]
  event.target.value = ''
  if (!files.length) return
  busy[row.id] = true
  notes[row.id] = `Uploading 0 of ${files.length}…`
  try {
    await social.addPhotos(row.id, files, (done) => {
      notes[row.id] = `Uploading ${done} of ${files.length}…`
    })
    notes[row.id] = 'Photos added.'
  } catch (error) {
    notes[row.id] = error.message
  } finally {
    busy[row.id] = false
  }
}
</script>

<template>
  <div class="material">
    <LoadError
      v-if="problem && !material"
      :message="problem"
      @retry="load"
    />
    <p
      v-else-if="!material"
      class="muted"
    >
      Loading what Zoya may use...
    </p>
    <template v-else>
      <p
        v-if="nothing"
        class="muted"
      >
        Nothing to post from yet. Finished work and products with a photo appear here.
      </p>

      <section v-if="material.work.length">
        <h3>Your finished work</h3>
        <p class="muted">
          Zoya plans posts only from work that may be posted.
        </p>
        <ul>
          <li
            v-for="row in material.work"
            :key="row.id"
            class="row"
          >
            <PostPicture
              :company-id="companyId"
              :kind="row.kind"
              :file-id="row.file_ids[0] ?? null"
              :has-link="row.has_link"
              :label="row.title"
              small
            />
            <div class="about">
              <strong data-own-words>{{ row.title }}</strong>
              <small class="muted">{{ row.line }}</small>
              <small
                v-if="row.client_work && !row.may_post"
                class="hint"
              >Ask your client first.</small>
              <small
                v-if="notes[row.id]"
                role="alert"
                class="error"
              >{{ notes[row.id] }}</small>
            </div>
            <label class="switch">
              <ToggleSwitch
                :model-value="row.may_post"
                :disabled="busy[row.id]"
                :aria-label="`May be posted: ${row.title}`"
                @update:model-value="(value) => toggle(row, value)"
              />
              <span>May be posted</span>
            </label>
          </li>
        </ul>
      </section>

      <section v-if="material.clips.length">
        <h3>Short clips</h3>
        <ul>
          <li
            v-for="row in material.clips"
            :key="row.id"
            class="row"
          >
            <PostPicture
              :company-id="companyId"
              kind="clip"
              :file-id="row.file_ids[0] ?? null"
              :label="row.title"
              small
            />
            <div class="about">
              <strong data-own-words>{{ row.title }}</strong>
              <small class="muted">{{ row.line }}</small>
            </div>
          </li>
        </ul>
      </section>

      <section v-if="material.products.length">
        <h3>Your products</h3>
        <p class="muted">
          A product is posted only with a photo and while it is in stock.
        </p>
        <ul>
          <li
            v-for="row in material.products"
            :key="row.id"
            class="row product"
          >
            <PostPicture
              :company-id="companyId"
              kind="photo"
              :file-id="row.file_ids[0] ?? null"
              :label="row.title"
              small
            />
            <div class="about">
              <strong data-own-words>{{ row.title }}</strong>
              <small class="muted">{{ row.line }}</small>
              <small
                v-if="!row.file_ids.length"
                class="hint"
              >Add a photo so Zoya can post it.</small>
              <form
                class="about-line"
                @submit.prevent="saveAbout(row)"
              >
                <InputText
                  v-model="abouts[row.id]"
                  :maxlength="mostAbout"
                  :aria-label="`About this product: ${row.title}`"
                  placeholder="About this product"
                  size="small"
                />
                <Button
                  type="submit"
                  label="Save"
                  severity="secondary"
                  text
                  size="small"
                  :disabled="busy[row.id] || (abouts[row.id] ?? '') === row.about"
                />
              </form>
              <small
                v-if="notes[row.id]"
                role="status"
                class="muted"
              >{{ notes[row.id] }}</small>
            </div>
            <label class="upload">
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                multiple
                :disabled="busy[row.id]"
                :aria-label="`Add photos: ${row.title}`"
                @change="(event) => addPhotos(row, event)"
              >
              <span class="link-button">Add photos</span>
            </label>
          </li>
        </ul>
      </section>
      <Message
        v-if="problem"
        severity="error"
        :closable="false"
      >
        {{ problem }}
      </Message>
    </template>
  </div>
</template>

<style scoped>
.material {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}
h3 {
  margin: 0 0 0.25rem;
  font-size: 1rem;
}
section > p {
  margin: 0 0 0.5rem;
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
.row {
  display: flex;
  align-items: flex-start;
  gap: 0.9rem;
  padding: 0.85rem 0;
  border-bottom: 1px solid var(--p-content-border-color, #eee);
}
.about {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
  overflow-wrap: anywhere;
}
.switch {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.8rem;
  text-align: center;
}
.hint {
  color: var(--p-amber-700, #92400e);
}
.error {
  color: var(--p-red-600, #c0392b);
}
.about-line {
  display: flex;
  gap: 0.25rem;
  margin-top: 0.35rem;
}
.about-line :deep(input) {
  flex: 1;
  min-width: 0;
}
.upload {
  position: relative;
  flex: none;
}
.upload input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
}
.upload input:focus-visible + .link-button {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.upload .link-button {
  cursor: pointer;
  white-space: nowrap;
}
@media (max-width: 30rem) {
  .row.product {
    flex-wrap: wrap;
  }
}
</style>
