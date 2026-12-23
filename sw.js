const VERSION = '2.10.0';
const CACHE = `arcanum-${VERSION}`;
const APP_SHELL = [
  './',
  './index.html',
  './manifest.webmanifest',
  './assets/icons/icon-192.png',
  './assets/icons/icon-512.png',
  './assets/textures/bone.png',
  './assets/textures/cloth_dark.png',
  './assets/textures/dark_robe.png',
  './assets/textures/goblin_skin.png',
  './assets/textures/leather.png',
  './assets/textures/plaster.png',
  './assets/textures/roof_tile.png',
  './assets/textures/slime_skin.png',
  './assets/textures/spider_chitin.png',
  './assets/textures/stone_castle.png',
  './assets/textures/wolf_fur.png',
  './assets/textures/wood_staff.png',
  './assets/audio/bolt_cast.wav',
  './assets/audio/circle_cast.wav',
  './assets/audio/fireball_cast.wav',
  './assets/audio/fireball_impact.wav',
  './assets/audio/footstep_bone.wav',
  './assets/audio/goblin_death.wav',
  './assets/audio/goblin_hit.wav',
  './assets/audio/meteor_fall.wav',
  './assets/audio/meteor_impact.wav',
  './assets/audio/soul_nova.wav',
  './assets/audio/spear_cast.wav',
  './assets/audio/spear_thunder.wav',
  './assets/audio/ui_page.wav',
  './assets/audio/ui_select.wav',
  './assets/models/skeleton.glb',
  './assets/models/slime.glb',
  './assets/models/bat.glb',
  './assets/models/goblin.glb',
  './assets/models/dire-wolf.glb',
  './assets/models/giant-spider.glb',
  './assets/models/skeleton-enemy.glb',
  './assets/models/dark-mage.glb',
  './assets/models/orc.glb',
  './assets/models/mimic.glb',
  './assets/models/stone-golem.glb',
  './assets/models/castle-kit.glb',
  './assets/models/magic-kit.glb',
  './assets/models/nature-kit.glb',
  './assets/manifest.json',
  './CREDITS.md'
];
const THREE_MODULES = [
  'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/loaders/GLTFLoader.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/utils/SkeletonUtils.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/environments/RoomEnvironment.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/EffectComposer.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/RenderPass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/UnrealBloomPass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/OutputPass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/ShaderPass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/Pass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/postprocessing/MaskPass.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/shaders/CopyShader.js',
  'https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/shaders/LuminosityHighPassShader.js'
];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.addAll(APP_SHELL);
    await Promise.allSettled(THREE_MODULES.map(async url => {
      const response = await fetch(url, { mode: 'cors' });
      if (response.ok) await cache.put(url, response.clone());
    }));
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(name => name.startsWith('arcanum-') && name !== CACHE)
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', event => {
  if (event.data && event.data.type === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        const cache = await caches.open(CACHE);
        cache.put('./index.html', response.clone());
        return response;
      } catch (error) {
        return caches.match('./index.html');
      }
    })());
    return;
  }
  const isThree = url.hostname === 'cdn.jsdelivr.net' && url.pathname.includes('/three@0.160.0/');
  const isStatic = url.origin === self.location.origin &&
    /\.(?:png|jpg|jpeg|webp|json|webmanifest|md|glb|ogg|mp3|wav)$/i.test(url.pathname);
  if (isThree || isStatic) {
    event.respondWith((async () => {
      const cached = await caches.match(request);
      if (cached) return cached;
      const response = await fetch(request);
      if (response.ok) {
        const cache = await caches.open(CACHE);
        cache.put(request, response.clone());
      }
      return response;
    })());
  }
});
