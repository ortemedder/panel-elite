#!/usr/bin/env python3
"""Prueba de la v2.12 de verdad: el panel, el sender v1.0b28 y un autosalto de mentira que hace lo mismo que el real (AS2 cada
segundo y los archivos de su carpeta). Avisos, motivo de la parada, llegada y tiempo por fase.
Uso: python3 probar_v212.py CARPETA_PANEL SENDER.py [SENDER_VIEJO.py]      (unos 3 minutos)"""
import json, os, re, shutil, socket, subprocess, sys, tempfile, threading, time
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
T = tempfile.mkdtemp(prefix="v212_"); base = os.path.join(T, "panel"); fallos = 0
shutil.copytree(sys.argv[1], base, ignore=shutil.ignore_patterns("__pycache__", "__cache__", "*.log", "as_fases.json", "panel_ajustes*"))
for n in ("ingenieros", "naves"):                            # en la Pi van en la carpeta del usuario
    if os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), n)): shutil.copytree(os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), n), os.path.join(base, n))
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
# --- el panel ---
RT = time.time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); ARG = list(sys.argv)
import cargar
P = cargar.cargar(os.path.join(base, "panel.py")); time.time = RT
P.play_inicio = lambda *a, **k: None; P.find_fb = lambda: ("/dev/null", 16, P.W * 2)
for n in ("touch_loop", "touch_loop2", "mouse_loop", "obs_loop"): setattr(P, n, lambda: None)
fb = os.path.join(base, "fb.bin"); open(fb, "wb").write(b"\0" * (1280 * 800 * 2))
def big_open():
    P.BIG.update(dev=fb, fb=open(fb, "r+b", buffering=0), w=1280, h=800, bpp=16, stride=2560, surf=P.pygame.Surface((1280, 800), 0, 32),
                 s16=P.pygame.Surface((1280, 800), 0, 16, (0xF800, 0x07E0, 0x001F, 0)), cell=P.pygame.Surface((P.W, P.H), 0, 32)); return True
P.big_open = big_open; P.load_cfg = lambda: None; P.save_cfg = lambda: None; P.cfg.update(stream=False, hdmi="panel", voice=True); P.cfg.setdefault("ev", {})
avisos, dichos, errs = [], [], []
_xa = P._xa_show; P._xa_show = lambda k, **a: (avisos.append((k, a.get("title"), a.get("big"), a.get("col"))), _xa(k, **a))[1]
P.voice_say = lambda t: dichos.append(t)
_pl = P.plog; P.plog = lambda *a, **k: ((errs.append(" ".join(map(str, a))) if ("ERROR" in " ".join(map(str, a)) or "Traceback" in " ".join(map(str, a))) and "ingenieros.json" not in " ".join(map(str, a)) else None), _pl(*a, **k))[1]
threading.Thread(target=P.main, daemon=True).start(); time.sleep(3)
P.ui.update(view=230, idle_on=False)
# --- el juego y el sender ---
J, CASA, PC = (os.path.join(T, x) for x in ("juego", "casa", "pc")); AD = CASA + "/Desktop/autosalto"
for x in (J, PC, AD): os.makedirs(x)
def ev(e): open(J + "/Journal.2026-12-25T070000.01.log", "a").write(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **e}) + "\n")
ev({"event": "Fileheader", "part": 1, "gameversion": "4.2.0.0"}); ev({"event": "Commander", "FID": "F0", "Name": "ORTEM ED DER"})
open(J + "/Status.json", "w").write('{"timestamp":"2026-12-25T07:00:03Z","event":"Status","Flags":16777240,"Flags2":0,"Pips":[4,4,4],"Fuel":{"FuelMain":100.0}}')
open(AD + "/autosalto.py", "w").write('VERSION = "v2.0 beta 155"\nREPOSTAR = True\nREPOSTAR_SI = 30\nREPOSTAR_SPANSH = 30\nPANEL = True\nIP_PANEL = "192.168.0.94"\n')
def sender(fich):
    s = open(fich, encoding="utf-8").read()
    s = re.sub(r'^PI_IP = "[^"]*"', 'PI_IP = "127.0.0.1"', s, count=1, flags=re.M); s = re.sub(r"^DIR = .*$", f"DIR = {J!r}", s, count=1, flags=re.M)
    s = re.sub(r"^EDMC_AUTO = \w+", "EDMC_AUTO = False", s, count=1, flags=re.M); s = re.sub(r"^AUTOSALTO_PY = .*$", f"AUTOSALTO_PY = {AD + '/autosalto.py'!r}", s, count=1, flags=re.M) if fich != ARG[2] else s
    open(PC + "/elite_sender.py", "w", encoding="utf-8").write(s)
    return subprocess.Popen([sys.executable, "-u", "elite_sender.py"], cwd=PC, env=dict(os.environ, HOME=CASA), stdout=open(T + "/log", "a"), stderr=subprocess.STDOUT)
# --- el autosalto de mentira: mismos paquetes, mismo orden y mismos archivos que la beta 155 ---
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); FIN = AD + "/autosalto_fin.json"
class Auto(threading.Thread):
    def __init__(self, sis="Sis"):
        super().__init__(daemon=True); self.e = {"fase": "Arrancando", "saltos": 0, "proc": 1, "fin": False}; self.t0 = time.time(); self.sis = sis; self.viaje = time.strftime("%Y-%m-%d %H:%M")
        if os.path.exists(FIN): os.remove(FIN)
        self.start()
    def pkt(self):
        e = self.e; n = e["saltos"]
        return {"fase": e["fase"], "salto": n + 1, "total": 9, "dest": f"{self.sis} {n + 1}", "clase": "N", "proc": e["proc"], "temp": 40, "fin": e["fin"], "v": "v2.0 beta 155", "t": time.time(), "calor": False, "fuel": 90.0, "cap": 132.0,
                "saltos": n, "dist": 400.0 * n, "seg": round(time.time() - self.t0), "gasto": 5.0 * n, "recogido": 0.0, "repostajes": 0, "vision": 3, "pausa": False, "pausa_p": False, "neu": True, "rep_on": False, "sobre": n, "sobre_rep": 0,
                "rep_cada": 25, "del": "libre", "mira_e": 0, "mira_a": 0, "hist": [[100, 0, 0]] * n, "media": 100.0, "media_sr": 100.0, "mejor": 90.0, "peor": 120.0, "sis": [2, 0, 0, 0, 0], "dis": [16, 16, "diario"], "duda": None, "sp": None}
    def manda(self): u.sendto(("AS2 " + json.dumps(self.pkt())).encode(), ("127.0.0.1", 47805))
    def run(self):
        while not self.e["fin"]: self.manda(); time.sleep(1)
    def log(self, t): u.sendto(("AS1 " + time.strftime("%H:%M:%S ") + t).encode(), ("127.0.0.1", 47805))
    def fase(self, f, proc=None): self.e["fase"] = f; self.e["proc"] = proc or self.e["proc"]
    def salta(self, seg=100):
        n = self.e["saltos"] = self.e["saltos"] + 1; s = f"{self.sis} {n}"
        nuevo = not os.path.exists(AD + "/registro_saltos.csv")
        with open(AD + "/registro_saltos.csv", "a") as f:
            if nuevo: f.write("viaje;hora;sistema;estrella;al;segundos;combustible;repostado;sobrecarga;fallo;consumo;reparados;ruta\n")
            f.write(f"{self.viaje};{time.strftime('%H:%M:%S')};{s};N;400,0;{seg};80;;si;;5,0;;A -> Z\n")
        ev({"event": "FSDJump", "StarSystem": s, "StarPos": [n, 0, 0], "SystemAddress": n, "JumpDist": 400, "FuelUsed": 5, "FuelLevel": 90})
    def acaba(self, fase, tipo=None, motivo="", dice=""):
        if dice: self.log(dice)
        self.log(f"Fin: {self.e['saltos']} saltos.")
        if tipo: json.dump({"t": time.time(), "tipo": tipo, "motivo": motivo}, open(FIN + ".x", "w")); os.replace(FIN + ".x", FIN)
        self.e["fase"] = fase; self.e["fin"] = True; time.sleep(1.1); self.manda()
est = lambda: P.as_estado(time.time()); d = lambda: P.state["data"] or {}; av = lambda: d().get("asviaje") or {}
parado = lambda: [a for a in avisos if a[1] == "AUTOSALTO PARADO"]
x = None
try:
    x = sender(ARG[2]); di("el panel recibe del sender nuevo", espera(lambda: d().get("Flags") and "par" in av(), 25), open(T + "/log").read()[-600:])
    print("--- en marcha"); a = Auto()
    a.fase("Alineando"); di("EN MARCHA, sin motivo ni avisos", espera(lambda: est()[0] == "EN MARCHA") and P.a12_fin(time.time()) is None and not avisos, (est(), avisos))
    time.sleep(6); a.salta(); a.fase("Proceso 5: cargando", 5); time.sleep(8); a.salta(); time.sleep(4)
    F = P.A12F; di("reparte el tiempo por fases", 5 <= F["viaje"].get("Alinear", 0) <= 9 and 10 <= F["viaje"].get("En la N", 0) <= 15 and F["nv"] == 2, F)
    open(AD + "/ruta_spansh.csv", "w").write('"System Name","Distance To Arrival","Distance Remaining","Neutron Star","Jumps"\n' + "".join(f'"Sis {k}","0","0","Yes","{3 if k % 2 else 1}"\n' for k in range(1, 12)))
    di("falta de toda la ruta: 9 puntos, 19 saltos", espera(lambda: av()["ruta"]["falta"]["n"] == 5 * 3 + 4 * 1), av().get("ruta"))
    t = P.a11_ruta_txt(av()["ruta"]); di("en marcha dice la hora de llegada", t.startswith("faltan 19 · ") and "~" in t and ":" in t, t)
    di("el anillo usa el 30 % del autosalto", P.as28_prevision({"fuel": 58, "cap": 132, "saltos": 2, "gasto": 10}, [("a", "N"), ("b", "K"), ("c", "N"), ("d", "G"), ("e", "K")]) == 5 - 1, P.AS28_REPOSTAR_SI)
    print("--- espera la ruta a mano"); a.fase("Esperando ruta a mano"); di("avisa una vez, con voz", espera(lambda: [w for w in avisos if w[2] == "TRAZA LA RUTA A MANO"]) and espera(lambda: any("TRAZA LA RUTA" in v for v in dichos)), (avisos, dichos))
    time.sleep(5); di("y no lo repite sin parar", len(avisos) == 1, avisos); n0 = dict(F["viaje"]); time.sleep(2); di("ese tiempo no cuenta en las fases", F["viaje"] == n0, F); a.fase("Saltando"); time.sleep(2)
    print("--- se para por un problema"); a.acaba("Terminado", "problema", "No consigo alinear", "No consigo alinear. Paro.")
    di("avisa con el motivo y la voz", espera(lambda: len(parado()) == 1 and parado()[0][2:] == ("No consigo alinear", P.RED)) and espera(lambda: any("AUTOSALTO PARADO. No consigo alinear" in v for v in dichos)), (avisos, dichos))
    di("PARADO en rojo y el motivo en pantalla", est()[:2] == ("PARADO", P.RED) and P.a12_txt(P.a12_fin(time.time())) == "PROBLEMA: No consigo alinear" and P.a12_fin(time.time())["sis"] == "Sis 2", (est(), P.a12_fin(time.time())))
    t = P.a11_ruta_txt(av()["ruta"]); di("parado dice cuánto queda, no la hora", t.startswith("faltan 19 · ~") and ("min" in t or " h" in t), t)
    di("los tiempos quedan guardados", espera(lambda: json.load(open(base + "/as_fases.json"))["nr"] == 2), os.listdir(base)); time.sleep(12); di("un solo aviso", len(parado()) == 1, avisos)
    print("--- otra vez en marcha y lo paras tú"); a = Auto(); a.fase("Alineando"); di("vuelve a EN MARCHA", espera(lambda: est()[0] == "EN MARCHA" and av()["par"] is None), (est(), av().get("par")))
    di("viaje nuevo: tiempos a cero; los de la ruta siguen", F["nv"] == 0 and F["nr"] == 2 and F["ruta"].get("En la N", 0) > 9, F); a.acaba("Parado", "parado"); time.sleep(12)
    di("PARADO en naranja y sin aviso", est()[:2] == ("PARADO", P.ORANGE) and P.a12_txt(P.a12_fin(time.time())) == "PARADO POR TI" and len(parado()) == 1, (est(), avisos))
    print("--- llega al destino"); a = Auto(); a.fase("Saltando"); time.sleep(3); a.salta(); a.acaba("Destino alcanzado", "destino", "Sis 1"); di("EN DESTINO en verde y sin aviso", espera(lambda: est()[:2] == ("EN DESTINO", P.GREEN)) and len(parado()) == 1, (est(), avisos))
    print("--- con la IP mal puesta en el autosalto (no llega ni un AS2)"); m = Auto.manda; Auto.manda = lambda self: None; P.AS.update(st=None, t=0.0)
    for k, mot in ((2, "sin brujula"), (3, "otra vez sin brujula")):
        a = Auto(); time.sleep(4); a.acaba("Terminado", "problema", mot); di(f"avisa igual, por el sender ({mot})", espera(lambda: len(parado()) == k and est()[:2] == ("PARADO", P.RED)), (avisos[-2:], est()))
    Auto.manda = m
    print("--- interruptores"); P.cfg["ev"]["asparada"] = False; a = Auto(); time.sleep(4); a.acaba("Terminado", "problema", "sin sobrecarga"); time.sleep(10)
    di("con el aviso apagado no avisa, pero el motivo se ve", len(parado()) == 3 and P.a12_txt(P.a12_fin(time.time())) == "PROBLEMA: Sin sobrecarga", (avisos, est()))
    P.cfg["ev"].update(asparada=True, asmotivo=False); di("con el motivo apagado, como la v2.11b", est()[:2] == ("TERMINADO", P.ORANGE) and P.a12_llegada(av()["ruta"], time.time()) is None, est()); P.cfg["ev"]["asmotivo"] = True
    if len(ARG) > 3:
        print("--- con el sender viejo (sin el motivo)"); x.kill(); x.wait(); os.remove(FIN); x = sender(ARG[3]); espera(lambda: d().get("sver") != "v1.0b28" and "asviaje" in d() and "par" not in av(), 25)
        a = Auto(); a.fase("Alineando"); time.sleep(4); n = len(parado()); a.acaba("Terminado", None, "", "Sigue la estrella delante del destino: no salto por la corona. Paro.")
        di("el motivo sale del REGISTRO", espera(lambda: len(parado()) == n + 1 and "no salto por la corona" in parado()[-1][2], 25), (avisos[-2:], list(P.AS["log"])[-3:]))
        a = Auto(); a.fase("Alineando"); time.sleep(4); a.log("Todo normal"); [a.log(f"linea {k}") for k in range(12)]; a.acaba("Terminado"); time.sleep(12); di("si no se sabe el motivo: TERMINADO, sin alarma", est()[0] == "TERMINADO" and len(parado()) == n + 1, (est(), avisos[-1:]))
    P.ui.update(view=230); P.cfg["as_tab"] = "viaje"; P.TAP_EV.set(); time.sleep(1.5); P.cfg["as_tab"] = "vuelo"; P.TAP_EV.set(); time.sleep(1.5)
    di("ni un error en el panel ni en el sender", not errs and "Traceback" not in open(T + "/log").read(), (errs[:2], open(T + "/log").read()[-500:]))
finally:
    if x: x.kill()
    shutil.rmtree(T, ignore_errors=True)
print("\nTODO BIEN" if not fallos else f"\nFALLAN {fallos}"); os._exit(1 if fallos else 0)
