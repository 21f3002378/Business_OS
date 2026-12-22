<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import { publicDoor } from '@/api/review.js'
import ReviewView from '@/components/clients/ReviewView.vue'
import { showPagesIn } from '@/lib/pageWords.js'

/** The page of the public link: a token, this one review, nothing else (D191). */

const route = useRoute()
const door = publicDoor(String(route.params.token))
const problem = ref('')
const language = ref('en')

onMounted(async () => {
  try {
    const found = await door.get()
    language.value = found.language
    showPagesIn(document.body, found.language === 'hi')
  } catch {
    problem.value = 'This link does not work.'
  }
})
onBeforeUnmount(() => showPagesIn(document.body, false))
</script>

<template>
  <main class="page">
    <h1>Your video</h1>
    <p v-if="problem">
      {{ problem }}
    </p>
    <ReviewView
      v-else
      :door="door"
    />
  </main>
</template>

<style scoped>
.page {
  max-width: 720px;
  margin: 0 auto;
  padding: 1rem;
  display: grid;
  gap: 1rem;
}
</style>
