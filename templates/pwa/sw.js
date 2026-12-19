{% load static %}"use strict";

// Gastos Cartão — service worker.
//
// Estratégia de cache:
// - Páginas navegadas (HTML) NUNCA são cacheadas: vão sempre à rede e, se
//   falharem, exibem a página offline pública. Isso evita dados de um usuário
//   aparecerem para outro no mesmo aparelho.
// - Apenas a página offline e arquivos de /static/ entram no Cache Storage.
// - A versão do cache vem de um hash do conteúdo dos estáticos e da página
//   offline (calculado no servidor), então cada alteração invalida o cache.

const CACHE_PREFIX = "gc-pwa";
const CACHE_VERSION = "{{ cache_version }}";
const STATIC_CACHE = `${CACHE_PREFIX}-static-${CACHE_VERSION}`;
const OFFLINE_URL = "{% url 'core:offline' %}";

const PRECACHE_URLS = [
  OFFLINE_URL,
  "{% static 'css/main.css' %}",
  "{% static 'js/main.js' %}",
  "{% static 'icons/icon-192.png' %}",
  "{% static 'icons/icon-512.png' %}",
  "{% static 'icons/apple-touch-icon.png' %}",
].map((url) => `${url}?v=${CACHE_VERSION}`);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(STATIC_CACHE)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith(`${CACHE_PREFIX}-`) && key !== STATIC_CACHE)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;

  if (request.method !== "GET") {
    return;
  }

  const url = new URL(request.url);

  // CDN (Bootstrap), fontes e outros domínios seguem direto para a rede.
  if (url.origin !== self.location.origin) {
    return;
  }

  // Navegação: rede primeiro; sem conexão, página offline pública.
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(async () => {
        const cached = await caches.match(OFFLINE_URL, { ignoreSearch: true });
        if (cached) {
          return cached;
        }
        return new Response("Você está sem conexão. Verifique sua internet e tente novamente.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      })
    );
    return;
  }

  // Estáticos do próprio site: cache primeiro, rede depois (e guarda no cache).
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.match(request, { ignoreSearch: true }).then((cached) => {
        if (cached) {
          return cached;
        }
        return fetch(request).then((response) => {
          if (response && response.ok && response.type === "basic") {
            const copy = response.clone();
            event.waitUntil(
              caches.open(STATIC_CACHE).then((cache) => cache.put(request, copy))
            );
          }
          return response;
        });
      })
    );
  }
});
