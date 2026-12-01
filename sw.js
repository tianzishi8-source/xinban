/* 离线缓存：打开过一次后，没网也能打开页面。
   页面（.html）先上网取最新的，取不到或超过 4 秒才用缓存，所以有网时总是新版本；
   图片、图标、字体先用缓存，同时在后台更新；服务器数据（supabase）一律不缓存。 */
const C = "xinban-8";
const PRE = ["./", "./index.html", "./i18n.js", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/apple-touch-icon.png", "./assets/e_duel.webp","./assets/e_mem.webp","./assets/e_test.webp","./assets/glow.webp","./assets/home_l.webp","./assets/home_p.webp","./assets/lake.webp","./assets/map.webp","./assets/stone.webp"];
self.addEventListener("install", e => e.waitUntil(caches.open(C).then(c => c.addAll(PRE)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())));
const put = (r, res) => { if (res && (res.ok || res.type === "opaque")) { const cp = res.clone(); caches.open(C).then(c => c.put(r, cp)); } return res; };
self.addEventListener("fetch", e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== "GET" || u.hostname.endsWith("supabase.co")) return;
  if (r.mode === "navigate" || u.pathname.endsWith(".html")) {
    const cached = () => caches.match(r, { ignoreSearch: true }).then(m => m || (/\/(index\.html)?$/.test(u.pathname) ? caches.match("./index.html") : undefined));
    const net = fetch(u.href, { cache: "no-cache", credentials: "same-origin" }).then(res => put(r, res)); /* 每次都向服务器核对，不用浏览器的旧存档 */
    e.respondWith(new Promise(done => {
      let over = false;
      const t = setTimeout(() => cached().then(m => { if (m && !over) { over = true; done(m); } }), 4000);
      net.then(res => { if (!over) { over = true; clearTimeout(t); done(res); } })
         .catch(() => cached().then(m => { if (!over) { over = true; clearTimeout(t); done(m || Response.error()); } }));
    }));
    return;
  }
  if (u.origin !== location.origin && !/fonts\.g(oogleapis|static)\.com$/.test(u.hostname)) return;
  e.respondWith(caches.match(r).then(m => { const net = fetch(r).then(res => put(r, res)).catch(() => m); return m || net; }));
});
