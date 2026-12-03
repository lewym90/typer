/* Typer – service worker (wersja 80): tylko powiadomienia push. Nic nie zapisuje w pamięci podręcznej. */
self.addEventListener('install', e => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (_) { d = {tytul: 'Typer', tresc: e.data ? e.data.text() : ''}; }
  e.waitUntil(self.registration.showNotification(d.tytul || 'Typer', {
    body: d.tresc || '', icon: 'ikona-typer-lew-192.png', badge: 'ikona-typer-lew-64.png', tag: d.tag || undefined, data: {url: d.url || './'}
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(l => {
    for (const c of l) { if ('focus' in c) { c.navigate(url).catch(() => {}); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
