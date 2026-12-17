<script setup>
import { nextTick, onMounted, useTemplateRef, watch } from 'vue'

/**
 * The one place at the right side: one panel at a time. It does not darken the page, so the
 * next employee can be clicked while it is open.
 */

const props = defineProps({
  title: { type: String, required: true },
})

const emit = defineEmits(['close'])

const panel = useTemplateRef('panel')

async function focus() {
  await nextTick()
  // The reader hears what opened; the next Tab goes into it
  panel.value?.focus({ preventScroll: true })
}
onMounted(focus)
watch(() => props.title, focus)
</script>

<template>
  <aside
    ref="panel"
    class="side-panel"
    :aria-label="title"
    tabindex="-1"
    @keydown.esc="emit('close')"
  >
    <header>
      <h2>{{ title }}</h2>
      <button
        type="button"
        class="close"
        :aria-label="`Close ${title}`"
        @click="emit('close')"
      >
        ×
      </button>
    </header>
    <div class="body">
      <slot />
    </div>
  </aside>
</template>

<style scoped>
.side-panel {
  display: flex;
  flex: 0 0 26rem;
  flex-direction: column;
  min-height: 0;
  border-left: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
  outline: none;
}

header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.75rem 1rem 0.5rem;
}

.close {
  width: 2.25rem;
  height: 2.25rem;
  border: 0;
  border-radius: 50%;
  background: none;
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 1.5rem;
  line-height: 1;
  cursor: pointer;
}

.close:hover {
  background: var(--p-surface-100);
}

.body {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 0.25rem 1rem 1.5rem;
}

/* A narrow laptop: it lies over the office */
@media (max-width: 68rem) {
  .side-panel {
    position: absolute;
    z-index: 12;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(26rem, 100%);
    box-shadow: -14px 0 40px rgb(11 42 30 / 15%);
  }
}

@media (max-width: 47.99rem) {
  .side-panel {
    width: 100%;
    border-left: 0;
  }
}
</style>
