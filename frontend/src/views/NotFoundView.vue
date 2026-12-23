<script setup>
import { RouterLink } from 'vue-router'
</script>

<template>
  <main class="page page-narrow lost">
    <h1>We could not find that page</h1>
    <p class="muted">
      The link may be old or mistyped.
    </p>
    <p>
      <RouterLink :to="{ name: 'home' }">
        Go to the overview
      </RouterLink>
    </p>
  </main>
</template>

<style scoped>
.lost {
  margin-top: 4rem;
  padding: 2rem 1.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 10px;
  background: var(--p-content-background);
  text-align: center;
}
</style>
