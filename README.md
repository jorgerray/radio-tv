# Radio&Tv

Directorio de emisoras de radio y canales de TV en abierto (TDT), con reproductor,
favoritos, historial, ecualizador donde la fuente lo permite y envío a Chromecast.

Se publica con GitHub Pages en https://jorgerray.github.io/radio-tv/

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `index.html` | **La web entera.** Lleva el CSS y el JavaScript incrustados, y la lista de canales propios en `window.TV_RADIO`. Es lo que se sirve. |
| `manifest.json` | Manifiesto de la app instalable: nombre, colores e iconos de 192 y 512 px. |
| `favicon.ico` | Icono clásico 16/32/48, en la raíz del sitio, para Safari y navegadores antiguos. |
| `apple-touch-icon.png` | El mismo icono de iOS, en la raíz del sitio. |
| `assets/favicon-32.png` · `assets/favicon-64.png` | Iconos de la pestaña y de los marcadores. |
| `assets/apple-touch-icon-180.png` | Icono al "Añadir a pantalla de inicio" en iPhone/iPad. |
| `assets/icono-192.png` · `assets/icono-512.png` | Iconos del manifiesto. |
| `assets/og.png` | Vista previa al compartir el enlace (1200×630). |
| `tools/cors-check.mjs` | Comprueba cada lunes qué fuentes permiten CORS y si su servidor responde. |
| `.github/workflows/cors.yml` | Ejecuta lo anterior los lunes a las 04:00 y publica `cors.json`. |
| `cors.json` | Lo genera la tarea. La app lo lee al arrancar. |
| `tools/a11y-audit.py` | Auditoría de contraste y de texto mínimo en los dos temas (para quien edite). |

## Importante para quien edite

`index.html` **se genera**; no se edita a mano. La fuente es la pareja
`Index.html` + `AppJs.html` del proyecto, y una vez empaquetada se copia aquí.

**No subir** `AppJs.html`, `Index.html` ni `Code.gs`: su contenido ya está dentro
de `index.html` y duplicarlos sirve código viejo con otro nombre.

## Si la comprobación semanal no publica nada

Settings → Actions → General → Workflow permissions → **Read and write
permissions**.
