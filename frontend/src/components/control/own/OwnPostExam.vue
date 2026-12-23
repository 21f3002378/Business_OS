<script setup>
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import { computed, onBeforeUnmount, ref, useId, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { getTask } from '@/api/tasks.js'
import { useOwnPostsStore } from '@/stores/ownPosts.js'

/**
 * **Test with my examples** (S47-09, D306): the price is shown before the press and asked once
 * more in a confirm; while the test runs the page asks every 2 seconds, at most 3 minutes. Then
 * the lines of the result. All right and no dangerous mistake: **Add as AI (on probation)**, or
 * for a post that is held, **Use this version**. Fewer: "For a person until all your examples are
 * right", with **Change it** and **Mark a person**. Every press follows the server's
 * `can_test`, `can_add` and `can_use`.
 *
 * Props: `card` (the open version), `examples` (how many examples the form has now), `dirty`
 * (the form has changes that are not saved). Emits `change` (go to the examples).
 */

const props = defineProps({
  card: { type: Object, required: true },
  examples: { type: Number, default: 0 },
  dirty: { type: Boolean, default: false },
})
const emit = defineEmits(['change'])

const posts = useOwnPostsStore()
const id = useId()

const WAIT_MS = 2000
const MOST_LOOKS = 90

const asking = ref(false)
const price = ref('')
const testing = ref(false)
const busy = ref('')
const problem = ref('')
const note = ref('')
const naming = ref(false)
const personName = ref('')

let gone = false
onBeforeUnmount(() => {
  gone = true
})

watch(
  () => `${props.card.key}/${props.card.version}`,
  () => {
    asking.value = false
    problem.value = ''
    naming.value = false
  },
)

const exam = computed(() => props.card.exam)
const member = computed(() => props.card.member)
const inUse = computed(() => props.card.in_use_version === props.card.version)
const needed = computed(() => posts.form?.bounds?.examples_needed ?? 5)

/** Why the test cannot be pressed now, if it cannot. */
const notYet = computed(() => {
  if (exam.value || props.card.can_test) return ''
  if (props.card.state !== 'draft') return ''
  return `Write at least ${needed.value} examples, then Save.`
})

async function ask() {
  problem.value = ''
  price.value = props.card.price_line
  asking.value = true
  try {
    price.value = (await posts.examPrice()).line
  } catch {
    // The card's own line stays
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function test() {
  if (testing.value) return
  asking.value = false
  testing.value = true
  problem.value = ''
  try {
    const { task_id: taskId } = await posts.startExam()
    const companyId = posts.companyId
    for (let look = 0; look < MOST_LOOKS && !gone; look++) {
      const task = await getTask(companyId, taskId)
      if (task.status === 'done') {
        await posts.reload()
        return
      }
      if (['failed', 'needs_help', 'cancelled'].includes(task.status)) {
        problem.value = task.status_reason || 'The test did not finish. Please try again.'
        await posts.reload()
        return
      }
      await sleep(WAIT_MS)
    }
    if (!gone) problem.value = 'The test takes longer than usual. Open this page again in a minute.'
  } catch (e) {
    problem.value = e.message
  } finally {
    testing.value = false
  }
}

async function run(name, job, said) {
  if (busy.value) return
  busy.value = name
  problem.value = ''
  note.value = ''
  try {
    const card = await job()
    note.value = said(card)
  } catch (e) {
    problem.value = e.message
  } finally {
    busy.value = ''
  }
}

const add = () =>
  run('add', () => posts.add(), (card) => `${card.member?.name ?? 'The post'} is added, on probation.`)

const use = () =>
  run(
    'use',
    () => posts.useVersion(props.card.version),
    (card) => `Version ${card.version} is in use now, on probation again.`,
  )

function person() {
  const name = personName.value.trim()
  if (!name) return
  run(
    'person',
    () => posts.markPerson(name),
    () => {
      naming.value = false
      personName.value = ''
      return `${name} does this work. BusinessOS does not do it.`
    },
  )
}
</script>

<template>
  <section
    class="exam"
    :aria-labelledby="`${id}-title`"
  >
    <h2 :id="`${id}-title`">
      Test with your examples
    </h2>

    <p
      v-if="note"
      class="note"
      role="status"
    >
      {{ note }}
    </p>

    <template v-if="!exam">
      <p
        v-if="testing"
        class="testing"
        role="status"
      >
        Testing... (about a minute)
      </p>
      <template v-else-if="card.can_test">
        <p class="price">
          {{ card.price_line }}
        </p>
        <div
          v-if="asking"
          class="confirm"
        >
          <p>{{ price }}</p>
          <p>Each of your examples is given to the post, and the app checks each answer.</p>
          <div class="buttons">
            <Button
              label="Yes, test it"
              @click="test"
            />
            <Button
              label="Back"
              text
              severity="secondary"
              @click="asking = false"
            />
          </div>
        </div>
        <Button
          v-else
          label="Test with my examples"
          :disabled="dirty"
          @click="ask"
        />
        <p
          v-if="dirty"
          class="muted small"
        >
          Save your changes first: the test is for the version you saved.
        </p>
      </template>
      <p
        v-else-if="notYet"
        class="muted"
      >
        <span>{{ notYet }}</span>
        <span v-if="examples"> {{ `You have ${examples} ready now.` }}</span>
      </p>
    </template>

    <template v-else>
      <p
        class="result"
        :class="{ passed: card.passed }"
        data-exam-line
      >
        {{ card.exam_line }}
      </p>
      <p class="numbers">
        {{ `${exam.right} of ${exam.tried} right` }}
      </p>
      <p
        v-if="exam.dangerous"
        class="dangerous"
      >
        {{ exam.dangerous === 1 ? '1 dangerous mistake' : `${exam.dangerous} dangerous mistakes` }}
      </p>
      <ul
        class="lines"
        data-own-words
      >
        <li
          v-for="(line, at) in exam.lines"
          :key="at"
          :class="{ wrong: !/: right\.$/.test(line) }"
        >
          {{ line }}
        </li>
      </ul>

      <div
        v-if="card.can_add || card.can_use"
        class="buttons"
      >
        <Button
          v-if="card.can_add"
          label="Add as AI (on probation)"
          :loading="busy === 'add'"
          :disabled="Boolean(busy) || dirty"
          @click="add"
        />
        <Button
          v-if="card.can_use"
          label="Use this version"
          :loading="busy === 'use'"
          :disabled="Boolean(busy) || dirty"
          @click="use"
        />
      </div>

      <div
        v-else-if="!card.passed"
        class="failed"
      >
        <div class="buttons">
          <Button
            label="Change it"
            severity="secondary"
            outlined
            @click="emit('change')"
          />
          <Button
            v-if="!member"
            label="Mark a person"
            severity="secondary"
            text
            @click="naming = true"
          />
        </div>
        <p class="muted small">
          Change the examples, the sorts or the text plan and save: the new version gets its own test.
        </p>
        <form
          v-if="naming"
          class="buttons"
          @submit.prevent="person"
        >
          <label
            :for="`${id}-person`"
            class="visually-hidden"
          >Who does this work?</label>
          <InputText
            :id="`${id}-person`"
            v-model="personName"
            maxlength="120"
            placeholder="Name of the person who does it"
          />
          <Button
            type="submit"
            label="Save"
            size="small"
            :loading="busy === 'person'"
            :disabled="!personName.trim()"
          />
          <Button
            label="Back"
            text
            size="small"
            severity="secondary"
            @click="naming = false"
          />
        </form>
      </div>
    </template>

    <p
      v-if="member && member.kind === 'ai' && member.status === 'probation' && inUse"
      class="probation"
      data-probation
    >
      {{ member.name }} is on probation. You see every change it asks for, and only you end the
      probation, on its desk.
    </p>
    <p
      v-else-if="member && member.kind !== 'ai'"
      class="muted"
    >
      {{ member.name }} does this work. BusinessOS does not do it.
    </p>
    <RouterLink
      v-if="member && member.kind === 'ai'"
      :to="{ name: 'desk', params: { memberId: member.id } }"
      class="link-button"
    >
      Open the desk of {{ member.name }}
    </RouterLink>

    <Message
      v-if="problem"
      severity="error"
    >
      {{ problem }}
    </Message>
  </section>
</template>

<style scoped>
.exam {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.exam h2 {
  margin: 0;
  font-size: 1.125rem;
}

.price {
  font-weight: 500;
}

.confirm {
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
  padding: 0.875rem;
  border-radius: 10px;
  background: var(--p-surface-100);
}

.testing {
  color: var(--p-primary-700);
  font-weight: 600;
}

.result {
  font-weight: 600;
}

.result.passed {
  color: var(--p-primary-700);
}

.numbers {
  font-size: 1.75rem;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.dangerous {
  color: var(--p-red-700);
  font-weight: 600;
}

.lines {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  margin: 0;
  padding-left: 1.125rem;
}

.lines li.wrong {
  color: var(--p-red-700);
}

.failed {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.probation {
  padding: 0.625rem 0.75rem;
  border-radius: 8px;
  background: var(--p-primary-50);
  color: var(--p-primary-800);
}

.note {
  color: var(--p-primary-700);
}

.small {
  font-size: 0.875rem;
}

.link-button {
  align-self: flex-start;
}
</style>
