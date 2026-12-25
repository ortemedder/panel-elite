#!/usr/bin/env python3
"""Prueba del sender v1.0b28 de verdad (en Linux, sin el juego): buscar el autosalto, ponerle la IP, el motivo de la parada,
lo que falta de la ruta e INICIAR con las casillas del lanzador.
Uso: python3 probar_sender_b28.py ../../pc_ortem/elite_sender.py [autosalto.py registro_saltos.csv]   (1 minuto)"""
import csv, json, os, re, shutil, socket, stat, subprocess, sys, tempfile, threading, time, zlib
SRC = open(sys.argv[1], encoding="utf-8").read(); fallos = 0
AS_PY = open(sys.argv[2], encoding="utf-8").read() if len(sys.argv) > 2 else \
    'VERSION = "v2.0 beta 155"\nREPOSTAR = True   # x\nREPOSTAR_SI = 30          # %\nREPOSTAR_SPANSH = 30      # %\nPANEL = True  # x\nIP_PANEL = "192.168.0.94" # IP\n'
CAB = "viaje;hora;sistema;estrella;al;segundos;combustible;repostado;sobrecarga;fallo;consumo;reparados;ruta\n"
REG = open(sys.argv[3], encoding="utf-8").read() if len(sys.argv) > 3 else CAB + "".join(
    f"2026-12-24 18:48;19:{i:02d}:00;Sis {i};{'N' if i % 3 else 'K'};{400 if i % 3 != 1 else 60};{150 if i % 3 != 1 else 60};80;;{'si' if i % 3 != 1 else ''};;5;;A -> Z\n" for i in range(30))

def di(txt, bien, extra=""):
    global fallos
    fallos += not bien
    print(("OK   " if bien else "MAL  ") + txt + ("" if bien else "   >>> " + str(extra)[:700]), flush=True)

class Panel:
    """La Pi de mentira: escucha 5005 (datos) y 47805 (REGISTRO) y, si se le dice, se anuncia."""
    def __init__(self):
        self.d, self.reg, self.anuncia, self.sigue = {}, [], False, True
        for p, fn in ((5005, self.datos), (47805, self.registro)):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", p)); s.settimeout(0.5); threading.Thread(target=fn, args=(s,), daemon=True).start()
        self.so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.so.bind(("127.0.0.1", 0))
        threading.Thread(target=self.hola, daemon=True).start()
    def datos(self, s):
        while self.sigue:
            try: b = s.recvfrom(65535)[0]
            except OSError: continue
            j = json.loads(zlib.decompress(b[1:]) if b[:1] == b"Z" else b)
            self.d.update(j)
    def registro(self, s):
        while self.sigue:
            try: self.reg.append(s.recvfrom(4096)[0].decode("utf-8", "ignore"))
            except OSError: pass
    def hola(self):
        while self.sigue:
            if self.anuncia: self.so.sendto(b"ELITEPANEL-HOLA|v2.12|ORTEM ED DER", ("127.0.0.1", 5007))
            time.sleep(1)
    def orden(self, t): self.so.sendto(("ELITEPANEL-AUTOSALTO|" + t).encode(), ("127.0.0.1", 5006))

T = tempfile.mkdtemp(prefix="b28_"); J, CASA, PC, BIN = (os.path.join(T, x) for x in ("juego", "casa", "pc", "bin"))
for x in (J, CASA, PC, BIN): os.makedirs(x)
SISTEMA = re.split(r"[;\n]", REG.strip().split("\n")[-1])[2]
def journal(sis, ruta=(), clase="N"):
    t = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(os.path.join(J, "Journal.2026-12-25T070000.01.log"), "a") as f:
        for e in ({"event": "StartJump", "JumpType": "Hyperspace", "StarSystem": sis, "StarClass": clase},
                  {"event": "FSDJump", "StarSystem": sis, "StarPos": [1, 2, 3], "SystemAddress": 1, "JumpDist": 50, "FuelUsed": 1, "FuelLevel": 20}):
            f.write(json.dumps({"timestamp": t, **e}) + "\n")
        if ruta:
            open(os.path.join(J, "NavRoute.json"), "w").write(json.dumps({"event": "NavRoute", "Route": [{"StarSystem": n, "StarClass": c} for n, c in ruta]}))
            f.write(json.dumps({"timestamp": t, "event": "NavRoute"}) + "\n")
open(os.path.join(J, "Journal.2026-12-25T070000.01.log"), "w").write('{"timestamp":"2026-12-25T07:00:00Z","event":"Fileheader","part":1,"gameversion":"4.2.0.0"}\n{"timestamp":"2026-12-25T07:00:01Z","event":"Commander","FID":"F0","Name":"ORTEM ED DER"}\n')
journal(SISTEMA)
open(os.path.join(J, "Status.json"), "w").write('{"timestamp":"2026-12-25T07:00:03Z","event":"Status","Flags":16777240,"Flags2":0,"Pips":[4,4,4],"Fuel":{"FuelMain":32.0}}')
s = re.sub(r'^PI_IP = "[^"]*"', 'PI_IP = "127.0.0.1"', SRC, count=1, flags=re.M)
s = re.sub(r"^DIR = .*$", f"DIR = {J!r}", s, count=1, flags=re.M); s = re.sub(r"^EDMC_AUTO = \w+", "EDMC_AUTO = False", s, count=1, flags=re.M)
open(os.path.join(PC, "elite_sender.py"), "w", encoding="utf-8").write(s)
open(os.path.join(BIN, "cmd"), "w").write(f'#!/bin/sh\necho "$@" >> {T}/cmd.txt\n'); os.chmod(os.path.join(BIN, "cmd"), 0o755)
def sender():
    env = dict(os.environ, HOME=CASA, PATH=BIN + ":" + os.environ["PATH"])
    return subprocess.Popen([sys.executable, "-u", "elite_sender.py"], cwd=PC, env=env, stdout=open(os.path.join(T, "log"), "a"), stderr=subprocess.STDOUT)
log = lambda: open(os.path.join(T, "log")).read()
def copia(ruta, edad, ver=None):
    os.makedirs(ruta); open(ruta + "/autosalto.py", "w", encoding="utf-8").write(AS_PY if not ver else re.sub(r'^VERSION = .*', f'VERSION = "{ver}"', AS_PY, count=1, flags=re.M))
    open(ruta + "/registro_saltos.csv", "w", encoding="utf-8").write(REG); t = time.time() - edad
    for f in os.listdir(ruta): os.utime(os.path.join(ruta, f), (t, t))
VIEJA, BUENA = CASA + "/autosalto_viejo/autosalto", CASA + "/Desktop/autosalto"
copia(VIEJA, 86400 * 9, "v1.99"); copia(BUENA, 3600)
AJ, FIN = BUENA + "/mis_ajustes.json", BUENA + "/autosalto_fin.json"
open(AJ, "w", encoding="utf-8").write('{\n  "NEUTRONES": true,\n  "Año": "ñ",\n  "REPOSTAR_SI": 45\n}\n')
def pon(f, j): open(f + ".x", "w", encoding="utf-8").write(json.dumps(j)); os.replace(f + ".x", f)
def espera(cond, seg=9):
    t = time.time()
    while time.time() - t < seg:
        try:
            if cond(): return True
        except (KeyError, TypeError, IndexError, OSError, ValueError): pass
        time.sleep(0.1)
    return False
p = Panel(); x = sender()
try:
    print("--- buscar el autosalto y ponerle la IP")
    di("lo encuentra solo, y de las dos copias coge la usada la última", espera(lambda: f"AUTOSALTO en {BUENA} v2.0 beta" in log() and "hay 2 copias" in log(), 15), log())
    time.sleep(7); di("sin que el panel conteste no toca nada", "IP_PANEL" not in open(AJ).read(), open(AJ).read())
    p.anuncia = True
    di("al contestar el panel le pone la IP", espera(lambda: json.load(open(AJ, encoding="utf-8")).get("IP_PANEL") == "127.0.0.1", 12), (open(AJ).read(), log()))
    di("los demás ajustes siguen igual", json.load(open(AJ, encoding="utf-8")) == {"NEUTRONES": True, "Año": "ñ", "REPOSTAR_SI": 45, "IP_PANEL": "127.0.0.1"} and "\n  " in open(AJ).read(), open(AJ).read())
    di("deja copia del archivo de antes", "IP_PANEL" not in open(AJ + ".bak").read(), "")
    di("lo dice en el REGISTRO del panel", espera(lambda: any("IP del panel puesta" in r and "192.168.0.94" in r for r in p.reg)), p.reg)
    m = os.path.getmtime(AJ); time.sleep(6); di("ya no lo vuelve a escribir", os.path.getmtime(AJ) == m)
    open(AJ, "w").write('{"IP_PANEL": "10.0.0.1", '); time.sleep(7)
    di("con el archivo roto no lo toca y avisa una vez", open(AJ).read() == '{"IP_PANEL": "10.0.0.1", ' and sum("no puedo leer mis_ajustes" in r for r in p.reg) == 1, p.reg)
    os.remove(AJ); di("sin archivo, lo crea solo con la IP", espera(lambda: json.load(open(AJ)) == {"IP_PANEL": "127.0.0.1"}, 9), os.listdir(BUENA))
    pon(AJ, {"IP_PANEL": "AUTO"}); time.sleep(6); di("un valor que no es una IP se respeta", json.load(open(AJ)) == {"IP_PANEL": "AUTO"}, open(AJ).read())
    print("--- por qué se ha parado")
    a = lambda: p.d.get("asviaje") or {}
    di("en marcha no hay motivo", espera(lambda: a()["par"] is None and a()["viaje"]["res"]["n"] > 0), a().get("par"))
    t0 = round(time.time(), 2); pon(FIN, {"t": t0, "tipo": "problema", "motivo": "No consigo alinear; ñ"})
    di("llega el motivo y el sistema", espera(lambda: a()["par"] == {"t": t0, "tipo": "problema", "mot": "No consigo alinear; ñ", "sis": SISTEMA}), a().get("par"))
    H = PC + "/autosalto_paradas.csv"; h = lambda: open(H, encoding="utf-8").read().strip().split("\n")
    di("queda en el historial", len(h()) == 2 and h()[1].split(";")[1:4] == ["problema", "No consigo alinear, ñ", SISTEMA], h())
    os.utime(BUENA + "/registro_saltos.csv"); time.sleep(5); di("no se apunta dos veces", len(h()) == 2, h())
    x.kill(); x.wait(); x = sender(); p.d.clear()
    di("tras reiniciar el sender sigue estando", espera(lambda: a()["par"]["tipo"] == "problema", 15), (a().get("par"), log()[-800:]))
    di("y no se repite en el historial", len(h()) == 2, h())
    os.remove(FIN); di("al arrancar otra vez el autosalto se quita", espera(lambda: a()["par"] is None), a().get("par"))
    pon(FIN, {"t": t0 + 50, "tipo": "destino", "motivo": "Colonia"}); di("la siguiente parada se apunta", espera(lambda: len(h()) == 3 and a()["par"]["tipo"] == "destino"), h())
    for malo in ("[]", "{", '{"tipo": 3}', '{"t": null, "tipo": "parado", "motivo": null}'):
        open(FIN, "w").write(malo); time.sleep(3.6)
    di("un archivo raro no lo rompe", x.poll() is None and a()["par"]["tipo"] == "parado" and "Traceback" not in log(), log()[-900:])
    print("--- lo que falta de toda la ruta")
    W = csv.writer(open(BUENA + "/ruta_spansh.csv", "w", encoding="utf-8", newline=""), quoting=csv.QUOTE_ALL)
    PT = [("Salida", "No", 0), (SISTEMA, "Yes", 5), ("P2", "Yes", 2), ("P3", "No", 1), ("P4", "Yes", 3), ("Fin", "No", 2)]
    W.writerow(["System Name", "Distance To Arrival", "Distance Remaining", "Neutron Star", "Jumps"]); [W.writerow([n, 0, 9, y, k]) for n, y, k in PT]; del W
    pon(BUENA + "/spansh_progreso.json", {"ultimo": SISTEMA})
    ok = espera(lambda: a()["ruta"]["falta"]["n"] == 2 + 1 + 3 + 2); f = (a().get("ruta") or {}).get("falta")
    di("cuenta los saltos de verdad, no los puntos (2+1+3+2 = 8)", ok, a().get("ruta"))
    di("el tiempo cuenta aparte los de sobrecarga (3 de 8)", ok and 8 * 40 < f["s"] < 8 * 400 and f["u"] > 100, f)
    journal(SISTEMA, [(SISTEMA, "N"), ("mitad", "K"), ("otra", "M"), ("P2", "N")])
    di("si el juego traza el tramo con 3 saltos, manda el juego (9)", espera(lambda: a()["ruta"]["falta"]["n"] == 9), a().get("ruta"))
    s0 = a()["ruta"]["falta"]["s"]; journal("mitad", clase="K"); di("tras saltar quedan 8 y menos tiempo", espera(lambda: a()["ruta"]["falta"]["n"] == 8 and a()["ruta"]["falta"]["s"] < s0), a().get("ruta"))
    open(BUENA + "/ruta_spansh.csv", "w").write("System Name\n" + "\n".join(n for n, _, _ in PT) + "\n")
    di("un CSV sin esas columnas también vale (un salto por punto)", espera(lambda: a()["ruta"]["falta"]["n"] == 2 + 3), a().get("ruta"))
    os.remove(BUENA + "/ruta_spansh.csv"); di("sin Spansh, la ruta del juego", espera(lambda: a()["ruta"]["src"] == "juego" and a()["ruta"]["falta"]["n"] == 2), a().get("ruta"))
    print("--- umbral de repostaje")
    pon(AJ, {"IP_PANEL": "127.0.0.1"}); di("el de autosalto.py", espera(lambda: a()["cfg"]["rep"] == 30 and a()["cfg"]["ver"].startswith("v2.0 beta")), a().get("cfg"))
    pon(AJ, {"IP_PANEL": "127.0.0.1", "REPOSTAR_SI": 45}); di("si está en mis_ajustes, ese", espera(lambda: a()["cfg"]["rep"] == 45), a().get("cfg"))
    pon(AJ, {"IP_PANEL": "127.0.0.1", "REPOSTAR": False}); di("sin repostar, ninguno", espera(lambda: a()["cfg"]["rep"] == 0), a().get("cfg"))
    print("--- INICIAR")
    orden = lambda: (open(T + "/cmd.txt").read().strip().split("\n") if os.path.exists(T + "/cmd.txt") else [""])[-1]
    p.orden("INICIAR"); di("sin las casillas guardadas arranca como antes y lo dice", espera(lambda: orden() == f"/c {sys.executable} {BUENA}/autosalto.py --panel || pause" and any("SIN las casillas" in r for r in p.reg)), (orden(), p.reg[-2:]))
    pon(BUENA + "/autosalto_arranque.json", {"exe": sys.executable, "args": ["--neutrones", "--reanudar", "--reparar", "--panel", "--prueba-ocr"]})
    time.sleep(0.5); p.orden("INICIAR"); di("con ellas, las mismas que el lanzador", espera(lambda: orden() == f"/c {sys.executable} {BUENA}/autosalto.py --neutrones --reparar --panel || pause" and any("como el lanzador: --neutrones --reparar" in r for r in p.reg)), (orden(), p.reg[-2:]))
    pon(BUENA + "/autosalto_arranque.json", {"exe": "/bin/rm", "args": "x"}); time.sleep(0.5); p.orden("INICIAR"); time.sleep(1)
    di("un archivo raro: como antes", orden() == f"/c {sys.executable} {BUENA}/autosalto.py --panel || pause", orden())
    shutil.rmtree(BUENA); n = len(p.reg); p.orden("INICIAR"); di("si se borra la carpeta, busca otra", espera(lambda: VIEJA in orden()), (orden(), log()[-600:]))
    shutil.rmtree(os.path.dirname(VIEJA)); p.orden("INICIAR"); di("si no hay ninguna, lo dice", espera(lambda: any("no encuentro la carpeta" in r for r in p.reg[n:])), p.reg[n:])
    di("ni un error en todo el rato", x.poll() is None and "Traceback" not in log() and "NO ENVÍO" not in log(), log()[-1500:])
finally:
    x.kill(); p.sigue = False; shutil.rmtree(T, ignore_errors=True)
print("\nTODO BIEN" if not fallos else f"\nFALLAN {fallos}"); os._exit(1 if fallos else 0)
