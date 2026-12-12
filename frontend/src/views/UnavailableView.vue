<script setup>
import Button from 'primevue/button'
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { safeRedirect } from '@/lib/redirect.js'

const route = useRoute()
const router = useRouter()
const busy = ref(false)

async function retry() {
  busy.value = true
  try {
    await router.replace(safeRedirect(route.query.redirect))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="page page-narrow">
    <h1>BusinessOS cannot be reached</h1>
    <p class="muted">
      Check your internet connection, then try again. If it keeps happening, the service may be
      down for a moment.
    </p>
    <div>
      <Button
        label="Try again"
        :loading="busy"
        @click="retry"
      />
    </div>
  </main>
</template>
