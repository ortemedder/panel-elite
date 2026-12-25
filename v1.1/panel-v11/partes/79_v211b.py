# Panel v2.11b (parte 79) · arreglos de la revisión del código del 25/12/2026 · va con el sender v1.0b27
#   1) EMITIR: la página del PC se engancha sola otra vez si el panel o la Pi se reinician, si se corta la red o si
#      estaban ocupadas las 3 conexiones (antes la imagen se quedaba congelada hasta pulsar F5). Mientras no hay
#      imagen, una franja abajo dice por qué: SIN CONEXIÓN CON LA PI, EMITIR APAGADO o YA HAY 3 MIRANDO.
#   2) AJUSTES: panel_ajustes.json se escribe en un fichero aparte y se cambia de golpe. Si se va la luz justo al
#      guardar queda el de antes entero (hasta la v2.11 podía quedar vacío y se perdían todos los ajustes).
# Las pantallas no cambian.

SENDER_OK = SENDER_REQ = "v1.0b27"

# ---------------------------------------------------------------------------------------------------------------
# 1) EMITIR: la página se reconecta sola
#    Cada página abierta pide la imagen con su clave (/hdmi?k=xxxx) y pregunta cada 3 s en /vivo si la Pi se la está
#    mandando. Si la Pi contesta pero no se la manda, vuelve a pedirla. /hdmi a secas (VLC, OBS) sigue igual.
# ---------------------------------------------------------------------------------------------------------------
WEB_ON = {}                                      # clave de la página -> conexiones de imagen abiertas
_web_lock = threading.Lock()

WEB_JS = """<script>
(function(){
const im = document.querySelector('img'); if (!im) return;
const base = im.dataset.src, k = Math.random().toString(36).slice(2, 10);
const av = document.createElement('div');
av.style.cssText = 'position:fixed;left:0;right:0;bottom:0;background:#5a0000;color:#fff;font:bold 20px Segoe UI,Arial;text-align:center;padding:8px;display:none;z-index:8';
document.body.appendChild(av);
let pedida = 0;
function pide(){ pedida = Date.now(); im.src = base + '?k=' + k + '&t=' + pedida; }
async function mira(){
  let j = null;
  const c = new AbortController(), fin = setTimeout(() => c.abort(), 4000);
  try { j = await (await fetch('/vivo?k=' + k, {cache: 'no-store', signal: c.signal})).json(); } catch(e) {}
  clearTimeout(fin);
  const t = !j ? 'SIN CONEXIÓN CON LA PI · vuelve sola' : !j.em ? 'EMITIR ESTÁ APAGADO EN EL PANEL' :
            !j.on && j.n >= 3 ? 'YA HAY 3 MIRANDO · en cuanto se cierre una, entra esta' : '';
  av.textContent = t; av.style.display = t ? 'block' : 'none';
  if (j && j.em && !j.on && Date.now() - pedida > 4000) pide();
  setTimeout(mira, 3000);
}
pide(); setTimeout(mira, 3000);
})();
</script>"""

STREAM_HTML = STREAM_HTML.replace(b"<img src='/hdmi'", b"<img data-src='/hdmi'").replace(
    b"</body>", WEB_JS.encode("utf-8") + b"</body>")

_stream_start_v211b = stream_start

def stream_start():
    if stream["srv"]:
        return
    _stream_start_v211b()
    srv = stream["srv"]
    if not srv:
        return                                   # no se pudo abrir el puerto (stream["err"] dice por qué)
    H0 = srv.RequestHandlerClass

    class HV(H0):
        def do_GET(self):
            path, _, q = self.path.partition("?")
            k = next((p[2:18] for p in q.split("&") if p.startswith("k=")), "")
            if path == "/vivo":
                data = json.dumps({"on": WEB_ON.get(k, 0), "n": stream["clients"], "em": bool(cfg.get("stream"))}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(data)
                return
            if path not in ("/hdmi", "/panel") or not k:
                return H0.do_GET(self)
            with _web_lock:
                WEB_ON[k] = WEB_ON.get(k, 0) + 1
            try:
                return H0.do_GET(self)
            finally:
                with _web_lock:
                    WEB_ON[k] -= 1
                    if WEB_ON[k] <= 0:
                        del WEB_ON[k]

    srv.RequestHandlerClass = HV

# ---------------------------------------------------------------------------------------------------------------
# 2) AJUSTES: guardar sin poder perderlos
# ---------------------------------------------------------------------------------------------------------------
_cfg_lock = threading.Lock()

def save_cfg():
    tmp = SETTINGS_FILE + ".tmp"
    try:
        with _cfg_lock:                          # el dedo, la web y el bucle pueden guardar a la vez
            for intento in range(5):
                try:
                    txt = json.dumps(cfg); break
                except RuntimeError:             # otro hilo ha cambiado un ajuste en mitad: se repite
                    if intento == 4:
                        raise
                    time.sleep(0.01)
            with open(tmp, "w") as fh:
                fh.write(txt)
            try:
                st = os.stat(SETTINGS_FILE); os.chown(tmp, st.st_uid, st.st_gid)     # que no cambie de dueño
            except OSError:
                pass
            os.replace(tmp, SETTINGS_FILE)
    except Exception as e:
        print("No guardo ajustes:", e)

CHANGES.append(("2.11b", "Arreglos: la web (EMITIR) se engancha sola si el panel se reinicia o se corta la red, sin F5; los ajustes ya no se pierden si se va la luz al guardar; sender v1.0b27: dice por qué no envía, ENVIANDO solo si envía de verdad y PI_IP en AUTO"))
PANEL_VER = "v2.11b · 25/12/2026 07:43"
