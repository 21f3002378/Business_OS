/* The service worker of BusinessOS. It does one thing: show a notice that something waits for
 * the owner, and open the app when it is tapped. It keeps nothing offline, so a page is never
 * old. The notice carries a short text from the server and never an amount. */

self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()))

self.addEventListener('push', (event) => {
  let note = { title: 'BusinessOS', body: 'Something waits for you', url: '/' }
  try {
    if (event.data) note = { ...note, ...event.data.json() }
  } catch {
    // A notice without readable data still says that something waits
  }
  event.waitUntil(
    self.registration.showNotification(note.title, {
      body: note.body,
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      data: { url: note.url },
    }),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const target = new URL(event.notification.data?.url || '/', self.location.origin).href
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((windows) => {
      const open = windows.find((each) => 'focus' in each)
      return open ? open.focus() : self.clients.openWindow(target)
    }),
  )
})
