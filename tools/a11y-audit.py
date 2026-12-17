#!/usr/bin/env python3
"""Auditoría de accesibilidad visual de Radio&Tv (contraste, texto mínimo, zonas táctiles).

Uso:  python3 tools/a11y-audit.py [ruta/a/index.html] [--json salida.json]

- Sirve la carpeta del archivo por HTTP local (con assets/ y manifest.json al lado).
- Abre la página en Chromium (Playwright) a 390 y 1280 px, en tema claro y oscuro,
  y recorre todos los textos visibles.
- Calcula el fondo efectivo subiendo por los ancestros y componiendo alfa
  (si hay background-image se marca la medición como aproximada).
- Lista lo que baja de 4,5:1 (3:1 si es texto grande), lo que mide de fuente
  menos que MIN_FONT_PX y los botones con zona táctil menor de MIN_TAP_PX.
"""
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import functools

from playwright.sync_api import sync_playwright

MIN_FONT_PX = 12.0
MIN_TAP_PX = 40.0
ANCHO_CONTRASTE = 4.5
ANCHO_GRANDE = 3.0

JS_AUDITY = r"""
() => {
  const parse = (c) => {
    if (!c) return null;
    const m = String(c).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[,\s\/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  };
  const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const lum = (c) => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const hex = (c) => '#' + [c.r, c.g, c.b].map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  const visible = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight * 3;
  };
  const bgOf = (el) => {
    const layers = []; let grad = false;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') grad = true;
      const c = parse(cs.backgroundColor);
      if (c && c.a > 0) layers.push(c);
      if (c && c.a >= 1) break;
    }
    let base = { r: 255, g: 255, b: 255 };
    for (let i = layers.length - 1; i >= 0; i--) {
      const l = layers[i];
      base = { r: l.r * l.a + base.r * (1 - l.a), g: l.g * l.a + base.g * (1 - l.a), b: l.b * l.a + base.b * (1 - l.a) };
    }
    return { color: base, grad };
  };
  const bad = [], small = [], taps = [];
  const seen = new Set();
  const all = document.querySelectorAll('body *');
  for (const el of all) {
    if (['SCRIPT', 'STYLE', 'SVG', 'PATH', 'OPTION'].includes(el.tagName)) continue;
    if (!visible(el)) continue;
    // texto propio del elemento (nodos de texto directos)
    let own = '';
    for (const n of el.childNodes) if (n.nodeType === 3) own += n.nodeValue;
    own = own.replace(/\s+/g, ' ').trim();
    if (!own) {
      const ph = el.getAttribute && (el.getAttribute('placeholder') || el.getAttribute('aria-label'));
      if (ph && ['INPUT', 'BUTTON', 'A'].includes(el.tagName)) own = '[' + ph + ']'; else continue;
    }
    const cs = getComputedStyle(el);
    const fs = parseFloat(cs.fontSize);
    const fw = Number(cs.fontWeight) || 400;
    const fg0 = parse(cs.color);
    if (!fg0) continue;
    const bg = bgOf(el);
    // opacidad acumulada del elemento sobre el fondo
    let op = 1, p = el;
    for (const n of [el]) { /* la opacidad del propio elemento ya la aplica getComputedStyle en su color */ }
    const fg = { r: fg0.r * fg0.a + bg.color.r * (1 - fg0.a), g: fg0.g * fg0.a + bg.color.g * (1 - fg0.a), b: fg0.b * fg0.a + bg.color.b * (1 - fg0.a) };
    const r = ratio(fg, bg.color);
    const large = fs >= 24 || (fs >= 18.66 && fw >= 700);
    const min = large ? 3.0 : 4.5;
    const key = el.tagName + '.' + el.className + '|' + own.slice(0, 24);
    if (r < min && !seen.has(key)) {
      seen.add(key);
      bad.push({ tag: el.tagName, cls: String(el.className).slice(0, 50), id: el.id || '', text: own.slice(0, 42), ratio: Math.round(r * 100) / 100, min, color: hex(fg), bg: hex(bg.color), fs: Math.round(fs * 10) / 10, fw, grad: bg.grad, rect: (() => { const b = el.getBoundingClientRect(); return [Math.round(b.x), Math.round(b.y + scrollY), Math.round(b.width), Math.round(b.height)]; })() });
    }
    if (fs < 12.0 && own && !seen.has('f' + key)) {
      seen.add('f' + key);
      small.push({ tag: el.tagName, cls: String(el.className).slice(0, 40), text: own.slice(0, 30), fs: Math.round(fs * 10) / 10 });
    }
    // zona táctil
    const esBoton = el.matches('button, a, [role=button], label.eq-toggle, input, select, summary') && !el.hidden;
    if (esBoton) {
      const b = el.getBoundingClientRect();
      if ((b.width < 40 || b.height < 40) && !seen.has('t' + key)) {
        seen.add('t' + key);
        taps.push({ tag: el.tagName, id: el.id || '', cls: String(el.className).slice(0, 36), w: Math.round(b.width), h: Math.round(b.height), text: (own || el.id).slice(0, 20) });
      }
    }
  }
  const doc = document.documentElement;
  return { bad, small, taps: taps.slice(0, 40), over: doc.scrollWidth - innerWidth, cards: document.querySelectorAll('#results .card').length };
}
"""


def servir(carpeta: pathlib.Path, puerto: int):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(carpeta))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("", puerto), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ruta = pathlib.Path(args[0]).resolve() if args else pathlib.Path(__file__).resolve().parent.parent / "index.html"
    carpeta = ruta.parent
    puerto = 9731
    httpd = servir(carpeta, puerto)
    base = f"http://127.0.0.1:{puerto}/{ruta.name}"
    salida = {}
    peticion = {"ok": False}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for esquema in ("light", "dark"):
            for ancho, alto in ((390, 844), (1280, 900)):
                ctx = b.new_context(viewport={"width": ancho, "height": alto}, locale="es-ES", color_scheme=esquema)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(base, wait_until="load")
                pg.wait_for_timeout(2800)
                if pg.is_visible("#eq-close"):
                    pg.click("#eq-close")
                    pg.wait_for_timeout(200)
                r = pg.evaluate(JS_AUDITY)
                clave = f"{esquema} {ancho}"
                salida[clave] = r
                print(f"── {clave}: {r['cards']} tarjetas · solape {r['over']}px · errores {len(errs)}")
                for x in r["bad"]:
                    print(f"   contraste {x['ratio']} < {x['min']}  {x['tag']}.{x['cls']} #{x['id']}  «{x['text']}»  {x['color']} sobre {x['bg']} {x['fs']}px/{x['fw']}" + (" (fondo con degradado)" if x["grad"] else ""))
                for x in r["small"]:
                    print(f"   texto {x['fs']}px  {x['tag']}.{x['cls']} «{x['text']}»")
                for x in r["taps"]:
                    print(f"   táctil {x['w']}×{x['h']}  {x['tag']} #{x['id']} .{x['cls']} «{x['text']}»")
                ctx.close()
        b.close()
    httpd.shutdown()
    if "--json" in sys.argv:
        destino = sys.argv[sys.argv.index("--json") + 1]
        pathlib.Path(destino).write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
        print("json →", destino)
    total_bad = sum(len(v["bad"]) for v in salida.values())
    total_small = sum(len(v["small"]) for v in salida.values())
    print(f"TOTAL: {total_bad} textos con contraste bajo, {total_small} textos < {MIN_FONT_PX}px")
    return 1 if total_bad or total_small else 0


if __name__ == "__main__":
    sys.exit(main())
