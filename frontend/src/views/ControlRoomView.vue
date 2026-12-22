<script setup>
import Button from 'primevue/button'
import Message from 'primevue/message'
import { computed, onMounted, ref } from 'vue'

import {
  addCredits,
  adminSession,
  getEverything,
  getErrors,
  getWrongResults,
  getLog,
  getOwner,
  blockOwner,
  getOwners,
  getCompanies,
  getCompanyUse,
  getModels,
  makeOwner,
  ownerPasswordLink,
  unblockOwner,
  putOwnerLimit,
  getSettings,
  getWishes,
  putSetting,
  verifyCode,
} from '@/api/admin.js'
import { newRequestId } from '@/lib/forms.js'

/**
 * The control room: one dark page for the admin, with a second step (the code of the phone).
 * It shows numbers and names of companies. Never stock, money, customers or talks.
 */

const open = ref(false)
const checked = ref(false)
const code = ref('')
const error = ref('')
const part = ref('everything')
const everything = ref(null)
const owners = ref([])
const settings = ref(null)
const log = ref([])
const problems = ref(null)
/** What owners marked as wrong (S34-04): the rows, the posts for the filter, the chosen post */
const wrong = ref(null)
const wrongRoles = ref([])
const wrongRole = ref('')
const companies = ref([])
const wishes = ref([])

/** One post on or off for the whole app: the setting holds the keys that are off. */
function switchPost(setting, key, off) {
  const others = setting.value.split(',').filter((each) => each && each !== key)
  const value = (off ? [...others, key] : others).join(',')
  setting.value = value
  change(setting, value)
}
/** The use of the company whose row is open, by employee and department. */
const companyUse = ref(null)

async function showUse(company) {
  if (companyUse.value?.id === company.id) {
    companyUse.value = null
    return
  }
  error.value = ''
  try {
    companyUse.value = { id: company.id, ...(await getCompanyUse(company.id)) }
  } catch (e) {
    error.value = e.message
  }
}
const models = ref(null)
const logFilter = ref('')
/** The owner who has a page of his own, with the companies. */
const selected = ref(null)
const adding = ref({})
const limits = ref({})
const newEmail = ref('')
const link = ref(null)

onMounted(async () => {
  try {
    open.value = (await adminSession()).open
    if (open.value) await load()
  } catch (e) {
    error.value = e.message
  }
  checked.value = true
})

async function load() {
  try {
    ;[everything.value, owners.value, settings.value, log.value] = await Promise.all([
      getEverything(),
      getOwners().then((r) => r.owners),
      getSettings(),
      getLog().then((r) => r.log),
    ])
  } catch (e) {
    error.value = e.message
  }
}

const shownLog = computed(() => {
  const word = logFilter.value.trim().toLowerCase()
  if (!word) return log.value
  return log.value.filter((row) =>
    `${row.action} ${row.target ?? ''} ${row.target_id ?? ''} ${row.at}`.toLowerCase().includes(word),
  )
})
const shownOwners = computed(() =>
  selected.value ? owners.value.filter((o) => o.user_id === selected.value.user_id) : owners.value,
)

async function showPart(key) {
  part.value = key
  if (key === 'companies') {
    try {
      companies.value = (await getCompanies()).companies
    } catch (e) {
      error.value = e.message
    }
  }
  if (key === 'wishes') {
    try {
      wishes.value = (await getWishes()).wishes
    } catch (e) {
      error.value = e.message
    }
  }
  if (key === 'models') {
    try {
      models.value = await getModels()
    } catch (e) {
      error.value = e.message
    }
  }
  if (key === 'wrong') await loadWrong()
  if (key === 'problems') {
    try {
      problems.value = (await getErrors()).errors
    } catch (e) {
      error.value = e.message
    }
  }
}

async function loadWrong() {
  try {
    const found = await getWrongResults(wrongRole.value)
    wrong.value = found.rows
    wrongRoles.value = found.roles
  } catch (e) {
    error.value = e.message
  }
}

async function openOwner(owner) {
  error.value = ''
  try {
    selected.value = await getOwner(owner.user_id)
  } catch (e) {
    error.value = e.message
  }
}

async function enter() {
  error.value = ''
  try {
    await verifyCode(code.value)
    open.value = true
    code.value = ''
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function add(owner) {
  const form = adding.value[owner.user_id] ?? {}
  const credits = Number.parseInt(form.credits, 10)
  if (!credits) {
    error.value = 'Write a number of credits.'
    return
  }
  error.value = ''
  try {
    await addCredits(owner.user_id, {
      credits,
      note: form.note ?? '',
      request_id: newRequestId(),
    })
    adding.value[owner.user_id] = {}
    await load()
  } catch (e) {
    error.value = e.message
  }
}

const limitOf = (owner) =>
  (limits.value[owner.user_id] ??= {
    calls_a_day: owner.calls_a_day ?? '',
    bonus: owner.bonus ?? '',
    bonus_until: owner.bonus_until ?? '',
  })

function more(owner, extra) {
  const form = limitOf(owner)
  form.bonus = (Number.parseInt(form.bonus, 10) || 0) + extra
  if (!form.bonus_until) {
    const end = new Date(Date.now() + 7 * 86_400_000)
    form.bonus_until = end.toISOString().slice(0, 10)
  }
}

async function saveLimit(owner) {
  const form = limitOf(owner)
  const number = (v) => (v === '' || v == null ? null : Number.parseInt(v, 10))
  error.value = ''
  try {
    await putOwnerLimit(owner.user_id, {
      calls_a_day: number(form.calls_a_day),
      bonus: number(form.bonus),
      bonus_until: form.bonus_until || null,
    })
    delete limits.value[owner.user_id]
    await load()
  } catch (e) {
    error.value = e.message
  }
}

/** The page shows a link once: it is sent to the owner, and nobody sees the password. */
function showLink(who, made) {
  link.value = {
    who,
    url: `${window.location.origin}${made.path}`,
    hours: made.expires_in_hours,
  }
}

async function addOwner() {
  error.value = ''
  try {
    const made = await makeOwner(newEmail.value.trim())
    newEmail.value = ''
    showLink(made.email, made)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function newPassword(owner) {
  error.value = ''
  try {
    showLink(owner.email, await ownerPasswordLink(owner.user_id))
  } catch (e) {
    error.value = e.message
  }
}

async function block(owner, yes) {
  error.value = ''
  try {
    await (yes ? blockOwner : unblockOwner)(owner.user_id)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

async function change(setting, value) {
  error.value = ''
  try {
    await putSetting(setting.key, value)
    await load()
  } catch (e) {
    error.value = e.message
  }
}

const dollars = (micros) => `$${(micros / 1_000_000).toFixed(2)}`
const biggest = (days) => Math.max(1, ...days.map((d) => d.calls))
</script>

<template>
  <main class="room">
    <header class="head">
      <h1>BusinessOS control room</h1>
    </header>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>

    <form
      v-if="checked && !open"
      class="code"
      @submit.prevent="enter"
    >
      <label for="room-code">The code of your authenticator app</label>
      <input
        id="room-code"
        v-model="code"
        inputmode="numeric"
        autocomplete="one-time-code"
        maxlength="12"
      >
      <Button
        type="submit"
        label="Open"
      />
    </form>

    <template v-if="open && everything">
      <nav
        class="tabs"
        aria-label="Control room"
      >
        <button
          v-for="[key, label] in [['everything', 'Everything'], ['owners', 'Owners'], ['companies', 'Companies'], ['models', 'Models'], ['wishes', 'Wishes'], ['wrong', 'Wrong results'], ['problems', 'Problems'], ['settings', 'Settings'], ['log', 'Log']]"
          :key="key"
          type="button"
          :aria-pressed="part === key"
          @click="showPart(key)"
        >
          {{ label }}
        </button>
      </nav>

      <section v-if="part === 'everything'">
        <p :class="everything.running.green ? 'light-green' : 'light-red'">
          {{ everything.running.green ? 'Everything runs.' : 'Something does not run:' }}
          <span
            v-for="problem in everything.running.problems"
            :key="problem"
          > {{ problem }}</span>
        </p>
        <ul class="numbers">
          <li><strong>{{ everything.numbers.owners }}</strong> owners</li>
          <li><strong>{{ everything.numbers.companies.real }}</strong> real companies</li>
          <li><strong>{{ everything.numbers.companies.sample }}</strong> sample companies</li>
          <li><strong>{{ everything.numbers.ai_employees }}</strong> AI employees</li>
          <li><strong>{{ everything.numbers.people }}</strong> people</li>
          <li><strong>{{ everything.numbers.work_today.done }}</strong> pieces of work done today</li>
          <li><strong>{{ everything.numbers.work_today.failed }}</strong> failed today</li>
          <li><strong>{{ everything.numbers.work_today.waiting_for_credits }}</strong> wait for credits</li>
          <li><strong>{{ everything.numbers.today.calls }}</strong> AI calls today ({{ dollars(everything.numbers.today.cost_micros) }})</li>
          <li><strong>{{ everything.numbers.this_month.calls }}</strong> AI calls this month ({{ dollars(everything.numbers.this_month.cost_micros) }})</li>
        </ul>
        <h2>AI calls, the last 30 days</h2>
        <div
          class="bars"
          role="img"
          aria-label="AI calls for each of the last 30 days"
        >
          <span
            v-for="day in everything.by_day"
            :key="day.day"
            :title="`${day.day}: ${day.calls} calls`"
            :style="{ height: `${(day.calls / biggest(everything.by_day)) * 100}%` }"
          />
        </div>
        <table>
          <caption>
            By kind of work
          </caption>
          <tbody>
            <tr
              v-for="row in everything.by_kind_of_work"
              :key="row.kind_of_work"
            >
              <th scope="row">
                {{ row.kind_of_work }}
              </th>
              <td>{{ row.calls }} calls</td>
              <td>{{ dollars(row.cost_micros) }}</td>
            </tr>
          </tbody>
        </table>
        <table>
          <caption>
            By AI model
          </caption>
          <tbody>
            <tr
              v-for="row in everything.by_model"
              :key="`${row.provider}-${row.model}`"
            >
              <th scope="row">
                {{ row.model }}
              </th>
              <td>{{ row.calls }} calls</td>
              <td>{{ dollars(row.cost_micros) }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section v-if="part === 'companies'">
        <table>
          <caption>
            All companies (names and kinds only; "AI use" shows counts of AI calls, never records or chats)
          </caption>
          <tbody>
            <tr
              v-for="company in companies"
              :key="company.id"
            >
              <th scope="row">
                {{ company.name }}
              </th>
              <td>{{ company.kind_of_business }}</td>
              <td>{{ company.owner }}</td>
              <td>{{ company.sample ? 'sample' : 'real' }}{{ company.archived ? ', put away' : '' }}</td>
              <td>{{ company.created }}</td>
              <td>
                <button
                  type="button"
                  :aria-expanded="companyUse?.id === company.id"
                  @click="showUse(company)"
                >
                  {{ companyUse?.id === company.id ? 'Close' : 'AI use' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="companyUse">
          <table
            v-for="[caption, rows, field] in [['By employee', companyUse.by_employee, 'name'], ['By department', companyUse.by_department, 'department']]"
            :key="caption"
          >
            <caption>
              {{ caption }}, the last {{ companyUse.days }} days
            </caption>
            <tbody>
              <tr
                v-for="row in rows"
                :key="row[field] ?? 'none'"
              >
                <th scope="row">
                  {{ row[field] ?? 'No department' }}
                </th>
                <td>{{ row.calls }} AI {{ row.calls === 1 ? 'call' : 'calls' }}</td>
                <td>{{ row.tokens }} tokens</td>
                <td>{{ dollars(row.cost_micros) }}</td>
              </tr>
              <tr v-if="!rows.length">
                <td>No AI calls in this time.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section v-if="part === 'models' && models">
        <p>The models file in use: {{ models.file }}</p>
        <table>
          <caption>
            Models and their price for a million words (US dollars)
          </caption>
          <tbody>
            <tr
              v-for="row in models.models"
              :key="row.model"
            >
              <th scope="row">
                {{ row.model }}
              </th>
              <td>{{ row.provider }}{{ row.local ? ' (on our computer)' : '' }}</td>
              <td>in {{ row.tokens_in_per_million }}</td>
              <td>out {{ row.tokens_out_per_million }}</td>
            </tr>
          </tbody>
        </table>
        <table>
          <caption>
            Used in the last {{ models.days }} days
          </caption>
          <tbody>
            <tr
              v-for="row in models.used"
              :key="`${row.provider}-${row.model}`"
            >
              <th scope="row">
                {{ row.model }}
              </th>
              <td>{{ row.calls }} calls</td>
              <td>{{ dollars(row.cost_micros) }}</td>
            </tr>
          </tbody>
        </table>
        <p
          v-for="(by_tier, level) in models.levels"
          :key="level"
        >
          Level {{ level }}: {{ Object.entries(by_tier).map(([t, m]) => `${t} ${m.join(', ')}`).join('; ') }}
        </p>
      </section>

      <section v-if="part === 'owners'">
        <form
          class="row"
          @submit.prevent="addOwner"
        >
          <input
            v-model="newEmail"
            aria-label="Email of the new owner"
            type="email"
            placeholder="Email of a new owner"
          >
          <Button
            type="submit"
            label="Make a login"
            size="small"
          />
        </form>
        <Message
          v-if="link"
          severity="success"
        >
          Send this link to {{ link.who }}. It works once, for {{ link.hours }} hours. They choose
          the password.
          <input
            :value="link.url"
            readonly
            aria-label="The link"
            @focus="$event.target.select()"
          >
        </Message>
        <p v-if="selected">
          <Button
            type="button"
            label="All owners"
            size="small"
            severity="secondary"
            @click="selected = null"
          />
        </p>
        <article
          v-for="owner in shownOwners"
          :key="owner.user_id"
          class="owner"
        >
          <h2>{{ owner.email }}</h2>
          <p v-if="!selected">
            <Button
              type="button"
              label="Open this owner"
              size="small"
              severity="secondary"
              text
              @click="openOwner(owner)"
            />
          </p>
          <ul
            v-else
            class="companies"
          >
            <li
              v-for="company in selected.companies"
              :key="company.id"
            >
              {{ company.name }} · {{ company.kind_of_business }} · {{ company.created }}
              <template v-if="company.sample">
                · sample
              </template>
              <template v-if="company.archived">
                · put away
              </template>
            </li>
            <li v-if="!selected.companies.length">
              No company yet.
            </li>
          </ul>
          <p>
            {{ owner.companies_real }} real and {{ owner.companies_sample }} sample companies,
            {{ owner.employees }} employees, {{ owner.this_month.calls }} AI calls this month
            ({{ dollars(owner.this_month.cost_micros) }}). Credits used {{ owner.credits_used }},
            left {{ owner.credits_left }}.
          </p>
          <p v-if="owner.blocked">
            <strong>Blocked.</strong> This login cannot log in and its AI employees are paused.
          </p>
          <p class="row">
            <Button
              type="button"
              label="New password link"
              size="small"
              severity="secondary"
              @click="newPassword(owner)"
            />
            <Button
              type="button"
              :label="owner.blocked ? 'Unblock' : 'Block this login'"
              size="small"
              :severity="owner.blocked ? 'secondary' : 'danger'"
              @click="block(owner, !owner.blocked)"
            />
          </p>
          <p v-if="owner.asked_for_credits">
            <strong>Asked for credits.</strong> {{ owner.request_note }}
          </p>
          <form
            class="row"
            @submit.prevent="add(owner)"
          >
            <input
              v-model="(adding[owner.user_id] ??= {}).credits"
              aria-label="Credits to add"
              inputmode="numeric"
              placeholder="Credits"
            >
            <input
              v-model="adding[owner.user_id].note"
              aria-label="How it was paid"
              placeholder="How it was paid"
            >
            <Button
              type="submit"
              label="Paid, add credits"
              size="small"
            />
          </form>
          <p>
            AI calls today: {{ owner.calls_today }} of {{ owner.calls_allowed }}.
          </p>
          <form
            class="row"
            @submit.prevent="saveLimit(owner)"
          >
            <input
              v-model="limitOf(owner).calls_a_day"
              aria-label="Calls a day"
              inputmode="numeric"
              :placeholder="`Calls a day (now ${owner.calls_default})`"
            >
            <input
              v-model="limitOf(owner).bonus"
              aria-label="More for a while"
              inputmode="numeric"
              placeholder="More for a while"
            >
            <input
              v-model="limitOf(owner).bonus_until"
              aria-label="Until"
              type="date"
            >
            <Button
              type="button"
              label="+100"
              size="small"
              severity="secondary"
              @click="more(owner, 100)"
            />
            <Button
              type="button"
              label="+200"
              size="small"
              severity="secondary"
              @click="more(owner, 200)"
            />
            <Button
              type="submit"
              label="Save limit"
              size="small"
            />
          </form>
        </article>
      </section>

      <section v-if="part === 'settings' && settings">
        <div
          v-for="setting in settings.settings"
          :key="setting.key"
          class="setting"
        >
          <label :for="`s-${setting.key}`">{{ setting.label }}</label>
          <fieldset
            v-if="setting.key === 'posts_off'"
            :id="`s-${setting.key}`"
          >
            <label
              v-for="post in settings.posts ?? []"
              :key="post.key"
              class="post-off"
            >
              <input
                type="checkbox"
                :checked="setting.value.split(',').includes(post.key)"
                @change="switchPost(setting, post.key, $event.target.checked)"
              >
              {{ post.title }}
            </label>
          </fieldset>
          <input
            v-else-if="typeof setting.default === 'boolean'"
            :id="`s-${setting.key}`"
            type="checkbox"
            :checked="setting.value"
            @change="change(setting, $event.target.checked)"
          >
          <input
            v-else
            :id="`s-${setting.key}`"
            :value="setting.value"
            @change="
              change(
                setting,
                typeof setting.default === 'number'
                  ? Number.parseInt($event.target.value, 10)
                  : $event.target.value,
              )
            "
          >
        </div>
        <h2>Prices (credits)</h2>
        <ul>
          <li
            v-for="(price, kind) in settings.prices"
            :key="kind"
          >
            {{ kind }}: {{ price }}
          </li>
        </ul>
      </section>

      <section v-if="part === 'wishes'">
        <p class="muted">
          What owners asked for that nobody can do yet. No company names.
        </p>
        <p v-if="!wishes.length">
          Nothing yet.
        </p>
        <ul class="log">
          <li
            v-for="wish in wishes"
            :key="wish.text"
          >
            <strong>{{ wish.text }}</strong>:
            {{ wish.companies }} {{ wish.companies === 1 ? 'company' : 'companies' }}
            ({{ wish.samples }} of them samples), last on {{ wish.last }}
          </li>
        </ul>
      </section>

      <section v-if="part === 'wrong'">
        <p class="muted">
          What owners marked as "this was wrong". Names are hidden. Only cases of sample companies
          may become exam cases.
        </p>
        <label class="wrong-filter">
          Post
          <select
            v-model="wrongRole"
            @change="loadWrong"
          >
            <option value="">
              All posts
            </option>
            <option
              v-for="role in wrongRoles"
              :key="role"
              :value="role"
            >
              {{ role }}
            </option>
          </select>
        </label>
        <p v-if="wrong && !wrong.length">
          Nothing yet.
        </p>
        <ul class="log">
          <li
            v-for="row in wrong ?? []"
            :key="row.task"
          >
            {{ row.on }} · <strong>{{ row.role }}</strong> · {{ row.work }} ·
            {{ row.is_sample ? 'sample' : 'real' }}: {{ row.words }}
            <span class="muted">(task {{ row.task.slice(0, 8) }})</span>
          </li>
        </ul>
      </section>

      <section v-if="part === 'problems'">
        <p
          v-if="problems && !problems.length"
          class="light-green"
        >
          Nothing went wrong, and nobody reported a problem.
        </p>
        <ul class="log">
          <li
            v-for="(row, index) in problems ?? []"
            :key="index"
          >
            {{ row.at }} ·
            <template v-if="row.kind === 'report'">
              <strong>Report</strong> from {{ row.email ?? 'a login' }} on {{ row.page }}
              ({{ row.browser }}): {{ row.words }}
            </template>
            <template v-else>
              <strong>Error {{ row.status }}</strong> on {{ row.route }} (number {{ row.request_id }})
            </template>
          </li>
        </ul>
      </section>

      <section v-if="part === 'log'">
        <input
          v-model="logFilter"
          aria-label="Find in the log"
          placeholder="Find, for example credits or block"
        >
        <ul class="log">
          <li
            v-for="(row, index) in shownLog"
            :key="index"
          >
            {{ row.at }} · {{ row.action }} {{ row.target ?? '' }} {{ row.target_id ?? '' }}
          </li>
        </ul>
      </section>
    </template>
  </main>
</template>

<style scoped>
.room {
  min-height: 100vh;
  padding: 1rem 1.25rem 3rem;
  background: #11161d;
  color: #e8ecf1;
}
.head h1 {
  font-size: 1.25rem;
}
.light-green {
  color: #6fcf97;
}
.light-red {
  color: #ff8b8b;
}
.tabs {
  display: flex;
  gap: 0.5rem;
  margin: 1rem 0;
}
.tabs button {
  padding: 0.5rem 0.875rem;
  border: 1px solid #3a4452;
  border-radius: 8px;
  background: none;
  color: inherit;
  cursor: pointer;
}
.tabs button[aria-pressed='true'] {
  background: #2d3a4d;
}
.numbers {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr));
  gap: 0.75rem;
  padding: 0;
  list-style: none;
}
.numbers li {
  padding: 0.75rem;
  border-radius: 10px;
  background: #1b2430;
}
.numbers strong {
  font-size: 1.5rem;
  display: block;
}
.bars {
  display: flex;
  align-items: flex-end;
  gap: 3px;
  height: 7rem;
}
.bars span {
  flex: 1;
  min-height: 2px;
  background: #5b9bd5;
}
table {
  width: 100%;
  margin: 1rem 0;
  border-collapse: collapse;
}
th,
td,
caption {
  padding: 0.375rem 0.5rem;
  text-align: left;
}
.owner {
  margin: 1rem 0;
  padding: 1rem;
  border-radius: 10px;
  background: #1b2430;
}
.row,
.setting {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: center;
  margin: 0.5rem 0;
}
.log {
  padding: 0;
  list-style: none;
  font-size: 0.875rem;
}
.code {
  display: grid;
  gap: 0.5rem;
  max-width: 20rem;
  margin: 3rem auto;
}
@media (width <= 40rem) {
  .numbers {
    grid-template-columns: 1fr;
  }
}
</style>
