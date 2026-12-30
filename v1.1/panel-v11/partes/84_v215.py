# Panel v2.15 «EMITIR en la pantalla de Alexa» (parte 84) · solo cambia la página web · el sender no cambia (v1.0b28)
#   Para ver http://IP:8080 en un Echo Show (navegador Silk) o en una tableta:
#   1) PANTALLA COMPLETA: en el Echo Show, el primer toque quita la barra de direcciones (el navegador no deja hacerlo sin
#      tocar). Si se sale, queda un botón en la esquina de abajo a la derecha para volver. En tabletas y móviles, solo el botón.
#   2) QUE NO SE CIERRE: Silk se cierra solo a los ~10 minutos sin tocar. Si se enciende, desde el primer toque la página reproduce un audio
#      mudo de 1 minuto y lo vuelve a cargar al acabar, para que cuente como en uso. Solo en Silk. La idea es de «Keep Silk
#      Open», de DaGammla (gitlab.com/DaGammla/keep-silk-open, MIT); aquí el audio lo crea la propia página, sin internet.
#      Viene APAGADO: a Ortem parece que no se le cierra. Se enciende en ALERTAS: ALEXA: QUE NO SE CIERRE (y recargar la página).
# En el PC, OBS y VLC no cambia nada.

EV_LIST.append(("webalexa", "ALEXA: QUE NO SE CIERRE"))
_load_cfg_v214 = load_cfg

def load_cfg():
    _load_cfg_v214()
    if not cfg.get("webalexa_v215"):             # apagado de fábrica (una vez): lo que no está en «ev» cuenta como encendido
        cfg["webalexa_v215"] = True
        cfg["ev"] = dict(cfg.get("ev") or {}, webalexa=False)

ALEXA_JS = """<script>
(function(){
const SILK = /silk/i.test(navigator.userAgent), TACTIL = SILK || matchMedia('(pointer: coarse)').matches;
const MUDO = SILK && /*MUDO*/true;
if (!TACTIL) return;
const raiz = document.documentElement, pedir = raiz.requestFullscreen || raiz.webkitRequestFullscreen;
const llena = () => !!(document.fullscreenElement || document.webkitFullscreenElement);
function completa(){
  if (!pedir || llena()) return;
  try { const p = pedir.call(raiz, {navigationUI: 'hide'}); if (p && p.catch) p.catch(() => {}); } catch(e) {}
}
if (pedir) {
  const b = document.createElement('div');
  b.id = 'completa'; b.textContent = '\\u26F6';
  b.style.cssText = 'position:fixed;right:6px;bottom:6px;width:52px;height:52px;line-height:52px;text-align:center;' +
    'font:30px/52px Arial;color:#ff8c00;background:rgba(0,0,0,.6);border:1px solid #a05800;border-radius:8px;cursor:pointer;z-index:10';
  b.addEventListener('click', completa);
  const pinta = () => { b.style.display = llena() ? 'none' : 'block'; };
  document.addEventListener('fullscreenchange', pinta);
  document.addEventListener('webkitfullscreenchange', pinta);
  document.body.appendChild(b); pinta();
}
if (!SILK) return;
const ov = document.getElementById('activar');
if (ov) ov.textContent = 'TOCA AQUÍ PARA PANTALLA COMPLETA Y VOZ';
document.addEventListener('click', completa, {once: true});
if (!MUDO) return;
function wavMudo(seg){                                   // 8000 Hz, mono, 8 bits: el silencio es 128
  const n = 8000 * seg, d = new DataView(new ArrayBuffer(44 + n));
  const t = (o, s) => { for (let i = 0; i < s.length; i++) d.setUint8(o + i, s.charCodeAt(i)); };
  t(0, 'RIFF'); d.setUint32(4, 36 + n, true); t(8, 'WAVEfmt '); d.setUint32(16, 16, true); d.setUint16(20, 1, true);
  d.setUint16(22, 1, true); d.setUint32(24, 8000, true); d.setUint32(28, 8000, true); d.setUint16(32, 1, true);
  d.setUint16(34, 8, true); t(36, 'data'); d.setUint32(40, n, true); new Uint8Array(d.buffer, 44).fill(128);
  return URL.createObjectURL(new Blob([d.buffer], {type: 'audio/wav'}));
}
const url = wavMudo(60), au = document.createElement('audio');
au.id = 'mudo'; document.body.appendChild(au);
let tocado = false;
function suena(){ au.src = url; const p = au.play(); if (p && p.catch) p.catch(() => {}); }
au.addEventListener('ended', suena);
document.addEventListener('click', () => { tocado = true; if (au.paused) suena(); });
setInterval(() => { if (tocado && au.paused) suena(); }, 20000);      // si Alexa habla y lo corta, vuelve solo
})();
</script>"""

STREAM_HTML = STREAM_HTML.replace(b"<title>", b"<meta name='viewport' content='width=device-width,initial-scale=1'><title>", 1)
STREAM_HTML = STREAM_HTML.replace(b"</body>", ALEXA_JS.encode("utf-8") + b"</body>")

_stream_start_v214 = stream_start

def stream_start():
    if stream["srv"]:
        return
    _stream_start_v214()
    srv = stream["srv"]
    if not srv:
        return
    H1 = srv.RequestHandlerClass

    class HA(H1):
        def do_GET(self):
            if self.path.split("?")[0] not in ("/", "/ver") or opt_on("webalexa"):
                return H1.do_GET(self)
            html = STREAM_HTML.replace(b"/*MUDO*/true", b"false")
            if "pequena" in self.path:
                html = html.replace(b"/hdmi", b"/panel")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html)

    srv.RequestHandlerClass = HA

CHANGES.append(("2.15", "EMITIR en la pantalla de Alexa (Echo Show): pantalla completa al primer toque, con botón para volver; en ALERTAS, ALEXA: QUE NO SE CIERRE (apagado de fábrica) pone un audio mudo por si el navegador se cierra solo"))
PANEL_VER = "v2.15 · 30/12/2026 09:55"
