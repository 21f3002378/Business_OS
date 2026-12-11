import Aura from '@primeuix/themes/aura'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'
import { createApp } from 'vue'

import './styles.css'

import { setUnauthenticatedHandler } from '@/api/client.js'
import App from '@/App.vue'
import { createAppRouter } from '@/router.js'
import { useSessionStore } from '@/stores/session.js'

const app = createApp(App)
const pinia = createPinia()
const router = createAppRouter()

app.use(pinia)
app.use(router)
app.use(PrimeVue, {
  // Light mode only for now: dark mode switches on only if this class is ever added.
  theme: { preset: Aura, options: { darkModeSelector: '.app-dark' } },
})

// The session ended while the app was open: start again from the login page,
// with nothing of the previous session left in memory.
const session = useSessionStore(pinia)
setUnauthenticatedHandler(() => {
  if (!session.isLoggedIn) return
  session.forget()
  const redirect = router.currentRoute.value.fullPath
  window.location.assign(router.resolve({ name: 'login', query: { redirect, expired: '1' } }).href)
})

app.mount('#app')
