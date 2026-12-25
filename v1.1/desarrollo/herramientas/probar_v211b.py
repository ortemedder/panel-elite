#!/usr/bin/env python3
"""Prueba de la v2.11b (parte 79): /vivo y reconexión de la web, y ajustes a prueba de cortes.  Uso: python3 probar_v211b.py PANEL.py
Crea panel_ajustes.json en la carpeta del panel: usar una copia, no el panel instalado."""
import json, os, signal, sys, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RT = time.time
import cargar
P = cargar.cargar(os.path.abspath(sys.argv[1])); time.time = RT
fallos = 0
def di(txt, bien):
    global fallos
    fallos += not bien
    print(("OK   " if bien else "MAL  ") + txt)

# ---------- web ----------
P.STREAM_PORT = 18080
P.cfg["stream"] = True; P.stream_start()
S = P.pygame.Surface((640, 400))
def fotogramas():
    n = 0
    while True:
        n += 1; S.fill((n % 255, 90, 10))
        with P.stream_lock:
            P.stream["small"] = P.stream["big"] = S; P.stream["seq"] += 1
        time.sleep(0.05)
threading.Thread(target=fotogramas, daemon=True).start()
U = "http://127.0.0.1:18080"
def vivo(k): return json.load(urllib.request.urlopen(f"{U}/vivo?k={k}", timeout=5))
def pide(k): r = urllib.request.urlopen(f"{U}/hdmi" + (f"?k={k}&t=1" if k else ""), timeout=5); r.read(3000); return r
html = urllib.request.urlopen(U, timeout=5).read().decode()
di("la página pide la imagen con su clave y pregunta en /vivo", "data-src='/hdmi'" in html and "/vivo?k=" in html and "<img src=" not in html)
di("la de la pantalla pequeña pide /panel", "data-src='/panel'" in urllib.request.urlopen(U + "/?pequena", timeout=5).read().decode())
di("sin abrir la imagen: on 0", vivo("a")["on"] == 0)
a = pide("a"); time.sleep(0.2); di("con la imagen abierta: on 1", vivo("a") == {"on": 1, "n": 1, "em": True})
b, c = pide("b"), pide(""); time.sleep(0.2)
try: pide("d"); di("la 4ª no entra", False)
except urllib.error.HTTPError as e: di(f"la 4ª no entra ({e.code}) y /vivo lo dice", e.code == 503 and vivo("d") == {"on": 0, "n": 3, "em": True})
for r in (a, b, c): r.close()
time.sleep(1); di("al cerrarlas no queda ninguna contada", vivo("a") == {"on": 0, "n": 0, "em": True} and not P.WEB_ON)
a = pide("a"); P.cfg["stream"] = False; time.sleep(0.5); di("EMITIR apagado: em false y se corta", vivo("a") == {"on": 0, "n": 0, "em": False})
P.cfg["stream"] = True; a = pide("a"); time.sleep(0.2); di("encendido otra vez: vuelve", vivo("a")["on"] == 1); a.close()

# ---------- ajustes ----------
f = P.SETTINGS_FILE
P.cfg["ev"] = {k: True for k, _ in P.EV_LIST}; P.save_cfg()
di("guarda lo mismo que tenía en memoria", json.load(open(f)) == P.cfg and not os.path.exists(f + ".tmp"))
rotos, N = 0, 200
for i in range(N):                                    # un proceso guardando sin parar, matado en un momento cualquiera
    pid = os.fork()
    if pid == 0:
        while True: P.save_cfg()
    time.sleep(0.003 + (i % 17) * 0.0007); os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
    try: json.load(open(f))
    except ValueError: rotos += 1
di(f"cortado {N} veces mientras guardaba: {rotos} ficheros rotos", rotos == 0)
fin = RT() + 3; malos = [0]
def cambia():
    n = 0
    while RT() < fin: n += 1; P.cfg[f"x{n % 50}"] = n; P.cfg.pop(f"x{(n + 7) % 50}", None)
def guarda():
    while RT() < fin: P.save_cfg()
def mira():
    while RT() < fin:
        try: json.load(open(f))
        except ValueError: malos[0] += 1
hs = [threading.Thread(target=t) for t in (cambia, guarda, guarda, mira)]
[h.start() for h in hs]; [h.join() for h in hs]
di(f"dos hilos guardando mientras otro cambia ajustes: {malos[0]} lecturas rotas", malos[0] == 0)
t = RT(); [P.save_cfg() for _ in range(200)]; di(f"guardar tarda {(RT() - t) / 200 * 1000:.2f} ms", True)
if os.geteuid() == 0:
    os.chown(f, 1000, 1000); P.save_cfg(); di("el fichero no cambia de dueño", os.stat(f).st_uid == 1000)
print("PRUEBA OK" if not fallos else f"PRUEBA CON {fallos} FALLOS")
os._exit(1 if fallos else 0)
