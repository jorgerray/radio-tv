// Comprobador de CORS de las fuentes de la app.
// Se ejecuta cada semana en GitHub Actions y publica cors.json en la raíz del
// sitio. La web lo lee al arrancar, así sabe qué emisoras se pueden ecualizar
// sin tener que abrir cada una.
//
// Regla: se prueba con Origin y una petición GET corta. Si el servidor
// devuelve Access-Control-Allow-Origin (o '*'), el host permite CORS.

const UA = 'Mozilla/5.0 (compatible; RadioTvCorsCheck/1.0)';
const TIMEOUT_MS = 8000;
const CONCURRENCY = 10;
const MAX_HOSTS = 400;

function log(...a) { console.error(...a); }

async function probe(host, sampleUrl) {
  const url = sampleUrl || `https://${host}/`;
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const res = await fetch(url, {
      method: 'GET',
      headers: { Origin: 'https://jorgerray.github.io', 'User-Agent': UA, Range: 'bytes=0-1024' },
      signal: ctrl.signal,
      redirect: 'follow'
    });
    const acao = res.headers.get('access-control-allow-origin');
    // 403/429 no son "sin CORS": el servidor bloquea bots. Se marcan como
    // desconocido (null) y el cliente aprende al reproducir.
    if (res.status === 403 || res.status === 429 || res.status === 503) {
      return { host, ok: null, code: res.status };
    }
    return { host, ok: !!acao, code: res.status };
  } catch (e) {
    return { host, ok: null, code: 0 };
  } finally {
    clearTimeout(t);
  }
}

async function pool(items, worker, size) {
  const out = [];
  let i = 0;
  const runners = Array.from({ length: size }, async () => {
    while (i < items.length) {
      const k = i++;
      out[k] = await worker(items[k]);
    }
  });
  await Promise.all(runners);
  return out;
}

function hostOf(u) {
  try {
    const x = new URL(u);
    if (x.protocol !== 'http:' && x.protocol !== 'https:') return '';  // rtsp/udp no aplican
    return x.host.toLowerCase();
  } catch { return ''; }
}

function schemeOf(u) {
  try { return new URL(u).protocol === 'http:' ? 'http' : 'https'; } catch { return 'https'; }
}

async function collectHosts() {
  const hosts = new Map();   // host -> una URL real de ese host

  // TV: enlaces de iptv-org
  try {
    const st = await (await fetch('https://iptv-org.github.io/api/streams.json')).json();
    st.slice(0, 3000).forEach((s) => { const h = hostOf(s.url); if (h && !hosts.has(h)) hosts.set(h, s.url); });
  } catch (e) { log('iptv-org streams:', e.message); }

  // Radio: las más escuchadas
  try {
    const r = await (await fetch('https://de1.api.radio-browser.info/json/stations/search?limit=400&order=clickcount&reverse=true&hidebroken=true', { headers: { 'User-Agent': UA } })).json();
    r.forEach((s) => { const u = s.url_resolved || s.url; const h = hostOf(u); if (h && !hosts.has(h)) hosts.set(h, u); });
  } catch (e) { log('radio-browser:', e.message); }

  return [...hosts.entries()].filter(([h]) => !/youtube|youtu\.be|googlevideo/.test(h)).slice(0, MAX_HOSTS);
}

const hosts = await collectHosts();
log(`Hosts a comprobar: ${hosts.length}`);
const results = await pool(hosts, ([h, sample]) => probe(h, sample), CONCURRENCY);

const out = { updated: new Date().toISOString(), total: results.length, hosts: {} };
let ok = 0, no = 0, unknown = 0;
for (const r of results) {
  if (r.ok === null) { unknown++; out.hosts[r.host] = { ok: null, code: r.code, t: Date.now() }; }
  else { out.hosts[r.host] = { ok: r.ok, code: r.code, t: Date.now() }; if (r.ok) ok++; else no++; }
}
log(`CORS sí: ${ok} · no: ${no} · sin concluir: ${unknown}`);

await (await import('node:fs/promises')).writeFile('cors.json', JSON.stringify(out, null, 1) + '\n');
