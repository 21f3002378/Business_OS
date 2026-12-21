<script setup>
import SkillPacks from '@/components/people/SkillPacks.vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import { ref, useId, watch } from 'vue'

import {
  addPerson,
  getWorkOf,
  giveWork,
  listPeople,
  makeLink,
  personAction,
} from '@/api/people.js'
import CopyText from '@/components/common/CopyText.vue'
import WorkCard from '@/components/people/WorkCard.vue'

/** The people of the company: add them, give work, let them in with a link, take the login away. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const people = ref([])
const work = ref({})
const error = ref('')
const busy = ref(false)
const name = ref('')
const title = ref('')
const skills = ref('')
const task = ref({})
/** The link that was just made, shown once. @type {import('vue').Ref<{ person: string, text: string } | null>} */
const link = ref(null)
const reallyLeave = ref(null)

async function load() {
  try {
    people.value = (await listPeople(props.companyId)).people
    for (const person of people.value) {
      work.value[person.id] = (await getWorkOf(props.companyId, person.id)).filter(
        (w) => !['done', 'cancelled'].includes(w.status),
      )
    }
    error.value = ''
  } catch (e) {
    error.value = e.message
  }
}
watch(() => props.companyId, load, { immediate: true })

/** Runs one change, then reads everything again. */
async function run(job) {
  busy.value = true
  error.value = ''
  try {
    await job()
    await load()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const add = () =>
  run(async () => {
    await addPerson(props.companyId, {
      name: name.value,
      title: title.value,
      skills: skills.value
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
    })
    name.value = title.value = skills.value = ''
  })

const give = (person) =>
  run(async () => {
    await giveWork(props.companyId, person.id, { title: task.value[person.id] ?? '' })
    task.value[person.id] = ''
  })

const invite = (person, kind) =>
  run(async () => {
    const made = await makeLink(props.companyId, person.id, kind)
    link.value = { person: person.name, text: `${window.location.origin}${made.path}` }
  })

const act = (person, what) =>
  run(async () => {
    await personAction(props.companyId, person.id, what)
    reallyLeave.value = null
    link.value = null
  })
</script>

<template>
  <section
    class="panel"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      People
    </h2>
    <p class="muted">
      Add the people who work with you. A person gets a login only through a link that you give
      them yourself. The app sends nothing.
    </p>

    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <div v-if="link">
      <p>The link for {{ link.person }}. It works once, for 7 days, and is shown only now.</p>
      <CopyText
        :text="link.text"
        :what="`the link for ${link.person}`"
        then="Now send it to them yourself."
      />
    </div>

    <ul class="people">
      <li
        v-for="person in people"
        :key="person.id"
      >
        <div class="head">
          <strong>{{ person.name }}</strong>
          <span class="muted">{{ person.title }}</span>
          <span class="muted">
            {{ person.has_login ? 'Has a login' : person.open_link ? 'Link made' : 'No login yet' }}
          </span>
        </div>
        <p
          v-if="person.skills.length"
          class="muted"
        >
          {{ person.skills.join(' · ') }}
        </p>
        <ul class="work">
          <WorkCard
            v-for="item in work[person.id] ?? []"
            :key="item.id"
            :company-id="companyId"
            :work="item"
            @changed="load"
          />
        </ul>
        <form
          class="row"
          @submit.prevent="give(person)"
        >
          <label :for="`${id}-${person.id}`">Give work</label>
          <input
            :id="`${id}-${person.id}`"
            v-model="task[person.id]"
            maxlength="200"
            autocomplete="off"
          >
          <Button
            type="submit"
            label="Give"
            size="small"
            :disabled="busy || !task[person.id]"
          />
        </form>
        <div class="row">
          <Button
            v-if="!person.has_login"
            label="Make a link to join"
            size="small"
            severity="secondary"
            :disabled="busy"
            @click="invite(person, 'invite')"
          />
          <Button
            v-if="person.has_login"
            label="Make a link for a new password"
            size="small"
            severity="secondary"
            :disabled="busy"
            @click="invite(person, 'password-link')"
          />
          <Button
            v-if="person.has_login"
            label="Take the login away"
            size="small"
            severity="secondary"
            :disabled="busy"
            @click="act(person, 'remove-login')"
          />
          <Button
            v-if="reallyLeave !== person.id"
            label="Has left"
            size="small"
            severity="secondary"
            @click="reallyLeave = person.id"
          />
          <Button
            v-else
            :label="`Yes, ${person.name} has left`"
            size="small"
            severity="danger"
            :disabled="busy"
            @click="act(person, 'leave')"
          />
        </div>
      </li>
    </ul>

    <form
      class="row"
      @submit.prevent="add"
    >
      <label :for="`${id}-name`">Name</label>
      <input
        :id="`${id}-name`"
        v-model="name"
        maxlength="120"
        autocomplete="off"
      >
      <label :for="`${id}-title`">Job</label>
      <input
        :id="`${id}-title`"
        v-model="title"
        maxlength="120"
        autocomplete="off"
      >
      <SkillPacks
        :title="title"
        @pick="skills = $event.join(', ')"
      />
      <label :for="`${id}-skills`">Skills (with commas)</label>
      <input
        :id="`${id}-skills`"
        v-model="skills"
        autocomplete="off"
      >
      <Button
        type="submit"
        label="Add a person"
        size="small"
        :disabled="busy || !name.trim() || !title.trim()"
      />
    </form>
  </section>
</template>

<style scoped>
.row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin-top: 0.5rem;
}
.people {
  padding: 0;
}
.people > li {
  list-style: none;
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--p-content-border-color, #e5e7eb);
}
.head {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  align-items: baseline;
}
.work {
  padding: 0;
  margin: 0;
}
</style>
