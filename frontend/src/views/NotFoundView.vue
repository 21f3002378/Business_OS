<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <main class="page page-narrow">
    <h1>We could not find that page</h1>
    <p class="muted">
      The link may be old or mistyped.
    </p>
    <p>
      <RouterLink :to="{ name: 'overview' }">
        Go to the overview
      </RouterLink>
    </p>
  </main>
</template>
