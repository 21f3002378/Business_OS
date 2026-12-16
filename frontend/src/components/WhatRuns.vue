<script setup>
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import { ref, useId, watch } from 'vue'

import { getRecipes, putRecipe } from '@/api/use.js'

/** What starts by itself in this company, each with a switch. */

const props = defineProps({ companyId: { type: String, required: true } })

const id = useId()
const recipes = ref([])
const error = ref('')
const busy = ref('')

watch(
  () => props.companyId,
  async (companyId) => {
    recipes.value = []
    error.value = ''
    try {
      const found = (await getRecipes(companyId)).recipes
      if (companyId === props.companyId) recipes.value = found
    } catch (e) {
      if (companyId === props.companyId) error.value = e.message
    }
  },
  { immediate: true },
)

async function flip(recipe, enabled) {
  if (busy.value) return
  busy.value = recipe.key
  error.value = ''
  try {
    const found = await putRecipe(props.companyId, recipe.key, enabled)
    recipes.value = recipes.value.map((each) => (each.key === found.key ? found : each))
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = ''
  }
}
</script>

<template>
  <section
    v-if="recipes.length || error"
    class="panel runs"
    :aria-labelledby="id"
  >
    <h2 :id="id">
      What runs by itself
    </h2>
    <p class="muted">
      Switched off, it does not start by itself. You can still ask for it.
    </p>
    <Message
      v-if="error"
      severity="error"
    >
      {{ error }}
    </Message>
    <ul>
      <li
        v-for="recipe in recipes"
        :key="recipe.key"
      >
        <label :for="`${id}-${recipe.key}`">
          <strong>{{ recipe.what }}</strong>
          <span class="muted">{{ recipe.when }}</span>
          <span
            v-if="recipe.who.length"
            class="muted"
          >{{ recipe.who.join(', then ') }}</span>
          <span
            v-if="recipe.waits_for_a_post"
            class="muted"
          >Waits until somebody holds every post it needs.</span>
        </label>
        <ToggleSwitch
          :input-id="`${id}-${recipe.key}`"
          :model-value="recipe.enabled"
          :disabled="busy !== '' || recipe.waits_for_a_post"
          @update:model-value="(value) => flip(recipe, value)"
        />
      </li>
    </ul>
  </section>
</template>

<style scoped>
.runs {
  padding: 1rem;
}
.runs h2 {
  margin-top: 0;
}
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}
li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.625rem 0;
  border-bottom: 1px solid var(--p-content-border-color);
}
li:last-child {
  border-bottom: 0;
}
label {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
label span {
  font-size: 0.8125rem;
}
</style>
