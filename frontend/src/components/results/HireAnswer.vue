<script setup>
/** The answer to a wish when nobody can be proposed: kindly, and with what is possible. */

defineProps({
  /** The result of an "org.hire" task. */
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="answer">
    <div>
      <p class="headline">
        {{ result.headline }}
      </p>
      <p v-if="result.reason">
        {{ result.reason }}
      </p>
    </div>
    <p
      v-if="result.wish"
      class="muted"
    >
      You wrote: “{{ result.wish }}”
    </p>
    <section v-if="result.cannot?.length">
      <h3>What nobody can do yet</h3>
      <ul>
        <li
          v-for="part in result.cannot"
          :key="part"
        >
          {{ part }}
        </li>
      </ul>
    </section>
    <section v-if="result.possible?.length">
      <h3>What you can hire somebody for</h3>
      <ul>
        <li
          v-for="offer in result.possible"
          :key="offer"
        >
          {{ offer }}
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.answer {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  overflow-wrap: anywhere;
}

.headline {
  font-size: 1.125rem;
  font-weight: 600;
}

ul {
  margin: 0.25rem 0 0;
  padding-left: 1.25rem;
}
</style>
