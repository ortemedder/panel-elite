#!/usr/bin/env python3
"""Prueba de la v2.13 (HOTSPOTS) de verdad: el panel, el sender v1.0b28 leyendo un journal, y un GitHub de mentira con una base
como la de EliteMining (inventada). Uso: python3 probar_v213.py CARPETA_PANEL SENDER.py      (unos 2 minutos)"""
import http.server, json, os, random, re, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
T = tempfile.mkdtemp(prefix="v213_"); base = os.path.join(T, "panel"); fallos = 0; ARG = [os.path.abspath(x) for x in sys.argv]
shutil.copytree(ARG[1], base, ignore=shutil.ignore_patterns("__pycache__", "__cache__", "*.log", "datos_robot", "panel_ajustes*"))
for n in ("ingenieros", "naves"):
    o = os.path.join(os.path.dirname(ARG[1]), n)
    if os.path.isdir(o) and not os.path.isdir(os.path.join(base, n)): shutil.copytree(o, os.path.join(base, n))
def di(txt, bien, extra=""):
    global fallos
    fallos += not bien
    print(("OK   " if bien else "MAL  ") + txt + ("" if bien else "   >>> " + str(extra)[:600]), flush=True)
def espera(cond, seg=12):
    t = time.time()
    while time.time() - t < seg:
        try:
            if cond(): return True
        except (KeyError, TypeError, IndexError, OSError, ValueError, AttributeError): pass
        time.sleep(0.1)
    return False
RT = time.time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cargar
P = cargar.cargar(os.path.join(base, "panel.py")); time.time = RT
from capturar_hotspots_v213 import base_falsa
HS = P.HS; P.HS_MIN_FILAS = 300; dire = os.path.dirname(P.HS_DB)
# --- A) la base: un GitHub de mentira ---
buena = os.path.join(T, "buena.db"); base_falsa(buena); CRUDO = open(buena, "rb").read()
def variante(sql):
    f = os.path.join(T, "v.db"); shutil.copy(buena, f); c = sqlite3.connect(f); c.executescript(sql); c.commit(); c.close(); return open(f, "rb").read()
RESP = {"main": None, "fija": None}; PET = []
class G(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        k = "main" if "/main/" in self.path else "fija"; PET.append((k, self.headers.get("If-None-Match"))); r = RESP[k]
        if r is None or isinstance(r, int): self.send_error(r or 404); return
        if self.headers.get("If-None-Match") == r[1]: self.send_response(304); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Length", str(r[2] if len(r) > 2 else len(r[0]))); self.send_header("ETag", r[1]); self.end_headers(); self.wfile.write(r[0])
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_address[1]}/"
def baja(main, fija=404):
    RESP.update(main=main, fija=fija); PET.clear(); HS["sig"] = 0.0; P.hs_al_dia(); return HS["err"]
restos = lambda: [x for x in os.listdir(dire) if "bajada" in x or "nueva" in x] if os.path.isdir(dire) else []
time.sleep(0.5)
P.HS_URLS[:] = ["http://127.0.0.1:1/main/x", "http://127.0.0.1:1/f/x"]
di("sin internet: lo dice y no hay base", baja(None) == "sin conexión con GitHub" and not HS["base"] and HS["sig"] > time.time() + 500, HS["err"])
P.hs_al_dia(); di("no insiste hasta que toca", not PET)
P.HS_URLS[:] = [URL + "main/x", URL + "f55534/x"]
for nom, r, e in (("una página web en vez de la base", (b"<html>" * 99, '"a"'), "no es la base"), ("descarga cortada", (CRUDO[:90000], '"a"', len(CRUDO)), "cortado"),
                  ("base rota por dentro", (CRUDO[:40960] + os.urandom(20480) + CRUDO[61440:], '"a"'), "rota"), ("404", 404, "404"),
                  ("sin una columna", (variante("ALTER TABLE hotspot_data RENAME COLUMN overlap_tag TO otra;"), '"a"'), "formato"),
                  ("una vista en vez de la tabla", (variante("ALTER TABLE hotspot_data RENAME TO t; CREATE VIEW hotspot_data AS SELECT * FROM t;"), '"a"'), "formato"),
                  ("casi vacía", (variante("DELETE FROM hotspot_data WHERE id > 200;"), '"a"'), "solo trae")):
    err = baja(r); di(f"{nom}: no se usa", e in err and not HS["base"] and not restos(), (err, restos()))
P.HS_MAX_B, m_ = 50000, P.HS_MAX_B; err = baja((CRUDO, '"a"')); P.HS_MAX_B = m_; di("demasiado grande: no se usa", "grande" in err and not HS["base"] and not restos(), err)
di("si la de hoy no vale, usa la probada", baja((b"nada", '"a"'), (CRUDO, '"b"')) == "" and HS["base"] and [k for k, _ in PET] == ["main", "fija"], (HS["err"], PET))
n0 = HS["base"]["n"]; di(f"base lista ({n0} anillos), sin restos", n0 > 900 and not restos())
PET.clear(); P.hs_al_dia(); di("con la base al día no pregunta a GitHub", not PET)
def vieja(): c = sqlite3.connect(P.HS_DB); c.execute("UPDATE meta SET v=? WHERE k='rev'", (str(time.time() - 31 * 86400),)); c.commit(); c.close(); HS["base"] = P.hs_abre()
vieja(); mt = os.stat(P.HS_DB).st_ino; baja((CRUDO, '"b"')); di("a los 30 días mira si hay otra: es la misma y no la baja", PET == [("main", '"b"')] and HS["base"]["rev"] > time.time() - 60 and os.stat(P.HS_DB).st_ino == mt, PET)
vieja(); baja((b"rota", '"c"')); di("la nueva viene mal: sigue la de antes", HS["base"]["n"] == n0 and HS["err"] and P.hs_estado({"starpos": [0, 0, 0]}) is None, HS["err"])
vieja(); baja((variante("DELETE FROM hotspot_data WHERE id > 1200;"), '"d"')); di("hay otra: la cambia", 0 < HS["base"]["n"] < n0 and HS["base"]["etag"] == '"d"', HS["base"])
open(P.HS_DB, "r+b").write(b"basura" * 50); di("la guardada se estropea: se borra y se baja otra vez", P.hs_abre() is None and not os.path.exists(P.HS_DB))
HS["base"] = None; baja((CRUDO, '"b"')); di("y vuelve a estar", HS["base"]["n"] == n0)
nombres = {"Platinum": 0, "Platino": 0, "Painite": 1, "Painita": 1, "LowTemperatureDiamond": 2, "Low Temp. Diamonds": 2, "Diamantes de baja temperatura": 2, "LTD": 2, "tritium": 3,
           "Tritio": 3, "Bromellite": 4, "Bromellita": 4, "Monazite": 5, "Monacita": 5, "Musgravite": 6, "Musgravita": 6, "Grandidierite": 7, "Grandidierita": 7, "Alexandrite": 8,
           "Alejandrita": 8, "Serendibite": 9, "Serendibita": 9, "Benitoite": 10, "Benitoíta": 10, "Opal": 11, "Void Opal": 11, "Void Opals": 11, "Ópalo del vacío": 11,
           "Rhodplumsite": 12, "Rodplumsita": 12, "Rhodplumsita": 12, "t": None, "Biológicas": None, "$SAA_SignalType_Geological;": None}
mal = {k: P.hs_min_de(k) for k, v in nombres.items() if P.hs_min_de(k) != v}; di("reconoce los minerales en inglés y en español", not mal, mal)
P.FACD["data"] = {"sistemas": {"Mio": {"inf": 40, "pos": [1.0, 2.0, 3.0], "hot": {"Mio 1 A Ring": {"Void Opals": 2, "LTD": 1, "t": 5}}},
                               "Perdido": {"inf": 0, "fuera": True, "pos": [1.0, 2.0, 4.0], "hot": {"Perdido 1 A Ring": {"Platinum": 2, "t": 5}}}}}
P.hs_cdsn_mira(); di("los de CDSN entran y los sistemas perdidos no", {k: v["min"] for k, v in HS["cdsn"].items()} == {("mio", "1 a"): {11: (2, 0, 0), 2: (1, 0, 0)}} and list(HS["casa"]) == ["Mio"], HS["cdsn"])
P.FACD["data"] = {"sistemas": {}}; P.hs_cdsn_mira()
# --- B) búsquedas contra la fuerza bruta ---
import math
pos = (-10.0, 0.0, -90.0); todos = P.hs_filas("x IS NOT NULL"); mal = []
HS.update(casa={"Uno": (0.0, 0.0, -100.0), "Dos": (-40.0, 5.0, -60.0)}, casa_l={"uno", "dos"})
for m in [None] + list(range(13)):
    for modo, _ in P.HS_MODOS:
        t_ = [r for r in todos if P.hs_cumple(r, m, modo) and (modo != "cdsn" or min(math.dist(r["pos"], q) for q in HS["casa"].values()) <= 20)]
        a, b = sorted(round(x[0], 2) for x in P.hs_buscar(m, modo, pos)), sorted(round(math.dist(pos, r["pos"]), 2) for r in t_)[:60]
        if a != b: mal.append((m, modo, a[:3], b[:3]))
di("56 búsquedas = fuerza bruta", not mal, mal)
# --- C) el panel de verdad, con pantalla de 1280x800 ---
P.play_inicio = lambda *a, **k: None; P.find_fb = lambda: ("/dev/null", 16, P.W * 2)
for n in ("touch_loop", "touch_loop2", "mouse_loop", "obs_loop"): setattr(P, n, lambda: None)
fb = os.path.join(base, "fb.bin"); open(fb, "wb").write(b"\0" * (1280 * 800 * 2))
def big_open():
    P.BIG.update(dev=fb, fb=open(fb, "r+b", buffering=0), w=1280, h=800, bpp=16, stride=2560, surf=P.pygame.Surface((1280, 800), 0, 32),
                 s16=P.pygame.Surface((1280, 800), 0, 16, (0xF800, 0x07E0, 0x001F, 0)), cell=P.pygame.Surface((P.W, P.H), 0, 32)); return True
P.big_open = big_open; P.load_cfg = lambda: None; P.save_cfg = lambda: None; P.cfg.update(stream=False, hdmi="panel", voice=True); P.cfg.setdefault("ev", {})
avisos, dichos, errs, copiados = [], [], [], []
_xa = P._xa_show; P._xa_show = lambda k, **a: (avisos.append((k, a.get("title"), a.get("big"), a.get("lines"))), _xa(k, **a))[1]
P.voice_say = lambda t: dichos.append(t)
_ir = P.ir_send; P.ir_send = lambda n: (copiados.append(n), _ir(n))[1]
_pl = P.plog; P.plog = lambda *a, **k: ((errs.append(" ".join(map(str, a))) if "ERROR" in " ".join(map(str, a)) or "Traceback" in " ".join(map(str, a)) else None), _pl(*a, **k))[1]
threading.Thread(target=P.main, daemon=True).start(); time.sleep(3)
# --- el juego y el sender ---
J, PC = os.path.join(T, "juego"), os.path.join(T, "pc"); os.makedirs(J); os.makedirs(PC)
r1 = next(r for r in todos if len(r["min"]) >= 3 and " " not in r["an"][:-2] and r["tipo"] and any(v[1] for v in r["min"].values()))
r2 = next(r for r in todos if r["sis"] != r1["sis"] and " " not in r["an"][:-2])
def ev(e): open(J + "/Journal.2026-12-26T200000.01.log", "a").write(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **e}) + "\n")
def status(cuerpo, fl=16777240): open(J + "/Status.json", "w").write(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": "Status", "Flags": fl, "Flags2": 0,
                                                                     "Pips": [4, 4, 4], "Fuel": {"FuelMain": 20.0}, **({"BodyName": cuerpo} if cuerpo else {})}))
ev({"event": "Fileheader", "part": 1, "gameversion": "4.2.0.0"}); ev({"event": "Commander", "FID": "F0", "Name": "PRUEBA"}); ev({"event": "LoadGame", "Commander": "PRUEBA", "Ship": "python", "Credits": 1})
ev({"event": "Location", "StarSystem": r1["sis"], "StarPos": list(r1["pos"]), "SystemAddress": 1, "Body": r1["sis"], "BodyType": "Star", "Docked": False}); status("")
s = open(ARG[2], encoding="utf-8").read(); s = re.sub(r'^PI_IP = "[^"]*"', 'PI_IP = "127.0.0.1"', s, count=1, flags=re.M)
s = re.sub(r"^DIR = .*$", f"DIR = {J!r}", s, count=1, flags=re.M); s = re.sub(r"^EDMC_AUTO = \w+", "EDMC_AUTO = False", s, count=1, flags=re.M)
open(PC + "/elite_sender.py", "w", encoding="utf-8").write(s)
sen = subprocess.Popen([sys.executable, "-u", "elite_sender.py"], cwd=PC, env=dict(os.environ, HOME=T), stdout=open(T + "/log", "a"), stderr=subprocess.STDOUT)
D = lambda: P.state["data"] or {}
di("el panel recibe del sender el sistema y su posición", espera(lambda: D()["system"] == r1["sis"] and D()["starpos"], 30), D().get("system"))
pl, _, letra = r1["an"].rpartition(" "); planeta = f"{r1['sis']} {pl}"; an1 = f"{r1['sis']} {r1['an']} Ring"
ev({"event": "Scan", "BodyName": planeta, "PlanetClass": "Gas giant", "SystemAddress": 1, "BodyID": 5, "DistanceFromArrivalLS": 500.0, "ReserveLevel": "PristineResources",
    "Rings": [{"Name": an1, "RingClass": "eRingClass_Metalic", "MassMT": 1, "InnerRad": 1, "OuterRad": 2}, {"Name": f"{planeta} Z Ring", "RingClass": "eRingClass_Icy", "MassMT": 1, "InnerRad": 1, "OuterRad": 2}]})
status(planeta)
anillos = lambda: {x[0]: x for x in D()["rings"]["rings"]}
di("cerca del planeta: YACIMIENTOS enseña los del anillo sin sondearlo", espera(lambda: anillos()[letra + " Ring"][2] and "EliteMining" in anillos()[letra + " Ring"][1]), D().get("rings"))
di("el anillo que nadie conoce sigue «sin sondear»", anillos().get("Z Ring", [0, 0, 1])[2] is None, D().get("rings"))
di("todavía no hay aviso", not [a for a in avisos if a[0] == "hotanillo"], avisos)
ev({"event": "SupercruiseExit", "StarSystem": r1["sis"], "Body": an1, "BodyType": "PlanetaryRing"}); status(an1)
hot = lambda: [a for a in avisos if a[0] == "hotanillo"]
di("llegas al anillo: aviso con sus hotspots", espera(lambda: len(hot()) == 1 and hot()[0][1] == f"ANILLO {r1['an']}: HOTSPOTS" and "OVERLAP" in hot()[0][2]), avisos)
di("y se dice por voz", espera(lambda: any("HOTSPOTS" in x and " DE " in x for x in dichos), 5), dichos[-4:]); print("     voz:", next((x for x in dichos if "HOTSPOTS" in x), ""), "| pantalla:", hot()[0][3] if hot() else "")
st = lambda f=an1: (status(f), time.sleep(2.5))
st(""); st(an1); di("sales y vuelves: no se repite", len(hot()) == 1, hot())
def toque(cond):
    if not espera(lambda: any(cond(a) for _, a in P.LZ["phits"]), 6): return False
    r = next(r for r, a in reversed(P.LZ["phits"]) if cond(a)); P.big_tap(*[v / t for v, t in zip(r.center, (1280, 800))]); time.sleep(0.6); return True
P.ui.update(view=240, idle_on=False, alert=None); P.xa["a"] = None
di("pantalla HOTSPOTS: elige TRITIO", toque(lambda a: a == ("hsmin", 3)) and P.cfg["hsmin"] == 3, P.cfg.get("hsmin"))
di("filtro OVERLAP", toque(lambda a: a == ("hsmodo", "ov")) and P.cfg["hsmodo"] == "ov" and espera(lambda: HS["res"] and all(x[1]["min"][3][1] for x in HS["res"])))
di("CUALQUIERA + TODOS y siguiente página", toque(lambda a: a == ("hsmin", None)) and toque(lambda a: a == ("hsmodo", "")) and toque(lambda a: a[0] == "hspag") and HS["pg"] == 1, HS["pg"])
fila = lambda: next((a for _, a in P.LZ["phits"] if a[0] == "hscopia"), None)
espera(fila); f0 = fila(); di("tocar un anillo copia su sistema en el PC", toque(lambda a: a == f0) and copiados == [f0[1]] and f0[1] == HS["res"][7][1]["sis"], (copiados, f0))
P.xa["a"] = None; P.ui["alert"] = None
di("pestaña MINERÍA", toque(lambda a: a[0] == "old" and a[2] > 30 and a[1] < 200 and a[2] < 60) and P.ui["view"] == 10, P.ui["view"])
R_ = P.oido_respuesta("¿qué hotspots hay aquí?")[0]; di("robot: ¿qué hotspots hay aquí?", R_.startswith(f"Anillo {r1['an']}: "), R_)
R_ = P.oido_respuesta("¿dónde hay platino cerca?")[0]; di("robot: ¿dónde hay platino cerca?", R_.startswith("Platino: anillo ") and HS["ver"] and P.hs_buscar(0, "", r1["pos"], 1)[0][1]["sis"] in R_, R_); print("     robot:", R_)
R_ = P.oido_respuesta("dónde vendo el platino")[0]; di("robot: lo de vender sigue igual", "diario" in R_ or "paga" in R_, R_)
# --- sondeas tú el anillo ---
ev({"event": "SAASignalsFound", "BodyName": an1, "SystemAddress": 1, "BodyID": 6, "Signals": [{"Type": "Platinum", "Count": 7}, {"Type": "LowTemperatureDiamond", "Type_Localised": "Diamantes de baja temperatura", "Count": 2}], "Genuses": []})
di("lo que sondeas manda sobre la base", espera(lambda: P.hs_info(D())["src"] == "mio" and P.hs_info(D())["min"][0][0] == 7 and set(P.hs_info(D())["min"]) == {0, 2}), P.hs_info(D()))
di("en YACIMIENTOS sale lo tuyo, tal cual lo da el juego", espera(lambda: anillos()[letra + " Ring"][2][0] == ["Platinum", 7]), D().get("rings"))
f_ = lambda: sqlite3.connect(os.path.join(dire, "panel.db")).execute("SELECT an, mins, x FROM anillos").fetchall()
di("y queda guardado en la Pi", espera(lambda: f_() == [(r1["an"], json.dumps({"0": 7, "2": 2}), r1["pos"][0])]), f_())
P.hs_mios_carga(); di("también tras reiniciar", (r1["sis"].lower(), r1["an"].lower()) in HS["mios"]); P.hs_cambio()
# --- si Status.json no diera el nombre del anillo, vale el journal ---
r3 = next(r for r in todos if r["sis"] not in (r1["sis"], r2["sis"]) and " " not in r["an"][:-2]); an3 = f"{r3['sis']} {r3['an']} Ring"
ev({"event": "FSDJump", "StarSystem": r3["sis"], "StarPos": list(r3["pos"]), "SystemAddress": 3, "JumpDist": 9.0, "FuelUsed": 1.0, "FuelLevel": 19.0}); status(""); espera(lambda: D()["system"] == r3["sis"]); time.sleep(1)
ev({"event": "SupercruiseExit", "StarSystem": r3["sis"], "Body": an3, "BodyType": "PlanetaryRing"}); status("", 16777224)
di("sin BodyName en Status.json también avisa", espera(lambda: len(hot()) == 2 and hot()[1][1] == f"ANILLO {r3['an']}: HOTSPOTS"), hot())
status("", 16777240); di("al volver al supercrucero ya no estás en él", espera(lambda: P.hs_aqui(D()) == ""), P.hs_aqui(D()))
# --- otro sistema, con el aviso apagado; luego todo apagado ---
P.cfg["ev"]["hotanillo"] = False
ev({"event": "FSDJump", "StarSystem": r2["sis"], "StarPos": list(r2["pos"]), "SystemAddress": 2, "JumpDist": 9.0, "FuelUsed": 1.0, "FuelLevel": 19.0}); espera(lambda: D()["system"] == r2["sis"])
an2 = f"{r2['sis']} {r2['an']} Ring"; st(an2); time.sleep(2)
di("aviso apagado en ALERTAS: no avisa, pero MINERÍA lo sabe", len(hot()) == 2 and P.hs_info(D()) and P.hs_info(D())["an"] == r2["an"], (hot(), P.hs_info(D())))
P.cfg["ev"]["hotspots"] = False; status(an2, 16777248); time.sleep(2.5)
di("todo apagado: YACIMIENTOS vuelve a lo del sender", "orig" not in (D().get("rings") or {}) and not P.hs_linea(P.BIG["surf"], 0, 0, 100, D()), D().get("rings"))
R_ = P.oido_respuesta("dónde hay platino")[0]; di("y el robot lo dice", "apagados" in R_, R_)
P.cfg["ev"]["hotspots"] = True; sen.terminate(); sen.wait(); srv.shutdown()
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); u.bind(("0.0.0.0", 5006)); u.settimeout(5)
P.hs_copia("Sistema de prueba", "1 A")
try: r_ = u.recvfrom(500)[0].decode()
except OSError as e: r_ = repr(e)
di("lo copiado sale hacia el PC, como en FACCIÓN > IR", r_ == "ELITEPANEL-CLIP|Sistema de prueba", r_)
di("sin errores en el panel", not errs, errs[:3])
print("\nPRUEBA", "OK" if not fallos else f"CON {fallos} FALLOS"); shutil.rmtree(T, ignore_errors=True); os._exit(bool(fallos))
