<script setup>
import { computed, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'

import { showPagesIn } from '@/lib/pageWords.js'
import { followPages } from '@/lib/speech.js'
import { useSessionStore } from '@/stores/session.js'

const session = useSessionStore()
const route = useRoute()
// The control room stays in English (D136)
const hindi = computed(
  () => session.user?.language === 'hi' && !route?.path.startsWith('/control-room'),
)

watch(
  hindi,
  (on) => {
    document.documentElement.lang = on ? 'hi' : 'en'
    showPagesIn(document.body, on)
    followPages(on)
  },
  { immediate: true },
)
onBeforeUnmount(() => showPagesIn(document.body, false))
</script>

<template>
  <RouterView />
</template>
