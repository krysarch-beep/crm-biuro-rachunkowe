// Service Worker wersji demo: przechwytuje żądania ramki z aplikacją (…/demo/app/…)
// i przekazuje je do strony startowej demo, na której w Pyodide działa Django.
// Sam niczego nie przechowuje — „serwerem” jest otwarta karta ze stroną demo.

const SCOPE = new URL(self.registration.scope);           // …/demo/app/
const APP_PATH = SCOPE.pathname.replace(/\/$/, '');        // …/demo/app
const HOST_PATH = new URL('../', SCOPE).pathname;          // …/demo/
const REDIRECTS = [301, 302, 303, 307, 308];

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (url.origin !== location.origin) return;
  if (url.pathname !== APP_PATH && !url.pathname.startsWith(APP_PATH + '/')) return;
  event.respondWith(forward(event.request, url));
});

async function findHost() {
  const all = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  return all.find((c) => {
    const p = new URL(c.url).pathname;
    return p === HOST_PATH || p === HOST_PATH + 'index.html';
  });
}

function htmlPage(status, text) {
  const html = `<!doctype html><meta charset="utf-8"><body style="font:16px system-ui;padding:2rem">
    <p>${text}</p><p><a href="${HOST_PATH}" target="_top">Otwórz stronę demo</a></p>`;
  return new Response(html, { status, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}

async function forward(request, url) {
  const host = await findHost();
  if (!host) {
    return htmlPage(503, 'Wersja demo działa tylko z otwartej strony startowej demo.');
  }
  const body = ['GET', 'HEAD'].includes(request.method) ? null : await request.arrayBuffer();
  const message = {
    type: 'crm-request',
    method: request.method,
    path: url.pathname,
    query: url.search,
    headers: Array.from(request.headers.entries()),
    body,
  };
  const reply = await new Promise((resolve) => {
    const channel = new MessageChannel();
    const timer = setTimeout(() => resolve(null), 120000);
    channel.port1.onmessage = (e) => { clearTimeout(timer); resolve(e.data); };
    host.postMessage(message, body ? [channel.port2, body] : [channel.port2]);
  });
  if (!reply) return htmlPage(504, 'Aplikacja nie odpowiedziała. Odśwież stronę demo.');

  if (REDIRECTS.includes(reply.status)) {
    const location = reply.headers.find(([k]) => k.toLowerCase() === 'location');
    if (location) return Response.redirect(new URL(location[1], url).href, reply.status);
  }
  const empty = [204, 304].includes(reply.status) || request.method === 'HEAD';
  return new Response(empty ? null : reply.body, { status: reply.status, headers: new Headers(reply.headers) });
}
