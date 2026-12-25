#!/usr/bin/env python3
"""Prueba del sender v1.0b27 de verdad (en Linux, sin el juego): qué dice y qué hace cuando algo falla.
Uso: python3 probar_sender_b27.py ../../pc_ortem/elite_sender.py      (tarda unos 2 minutos)"""
import json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time
SRC = open(sys.argv[1], encoding="utf-8").read(); fallos = 0
JR = '{ "timestamp":"2026-12-25T07:00:00Z", "event":"Fileheader", "part":1, "gameversion":"4.2.0.0" }\n' \
     '{ "timestamp":"2026-12-25T07:00:01Z", "event":"Commander", "FID":"F0", "Name":"ORTEM ED DER" }\n' \
     '{ "timestamp":"2026-12-25T07:00:02Z", "event":"Location", "StarSystem":"Sol", "StarPos":[0,0,0], "Body":"Sol", "BodyType":"Star" }\n'
ST = '{ "timestamp":"2026-12-25T07:00:03Z", "event":"Status", "Flags":16777240, "Flags2":0, "Pips":[4,4,4], "Fuel":{"FuelMain":32.0} }'

def di(txt, bien, extra=""):
    global fallos
    fallos += not bien
    print(("OK   " if bien else "MAL  ") + txt + ("" if bien else "   >>> " + str(extra)[:600]), flush=True)

class Sender:
    """Una copia del sender con su carpeta del juego de mentira."""
    def __init__(self, ip="127.0.0.1", casas=(), juego=True, extra="", envuelve=()):
        self.d = tempfile.mkdtemp(prefix="b27_"); self.j = os.path.join(self.d, "juego")
        s = re.sub(r'^PI_IP = "[^"]*"', f'PI_IP = "{ip}"', SRC, count=1, flags=re.M)
        s = re.sub(r"^PI_CASAS = \[[^\]]*\]", "PI_CASAS = " + json.dumps(list(casas)), s, count=1, flags=re.M)
        s = re.sub(r"^DIR = .*$", f"DIR = {self.j!r}", s, count=1, flags=re.M)
        s = re.sub(r"^EDMC_AUTO = \w+", "EDMC_AUTO = False", s, count=1, flags=re.M)
        if extra: s = s.replace('print("Sender", SENDER_VER)\n', extra + '\nprint("Sender", SENDER_VER)\n', 1)
        open(os.path.join(self.d, "elite_sender.py"), "w", encoding="utf-8").write(s)
        if juego: self.pon_juego()
        self.p = subprocess.Popen([*envuelve, sys.executable, "-u", "elite_sender.py"], cwd=self.d, text=True,
                                  stdout=open(os.path.join(self.d, "log"), "w"), stderr=subprocess.STDOUT)
    def pon_juego(self):
        os.makedirs(self.j, exist_ok=True)
        open(os.path.join(self.j, "Journal.2026-12-25T070000.01.log"), "w").write(JR)
        open(os.path.join(self.j, "Status.json"), "w").write(ST)
    def log(self): return "\n".join(l for l in open(os.path.join(self.d, "log")).read().split("\n") if not re.search("EDSM|EDCAS|Tick|urlopen", l))
    def est(self):
        try: return json.load(open(os.path.join(self.d, "sender_estado.json")))
        except (OSError, ValueError): return {}
    def vivo(self): return self.p.poll() is None
    def fin(self): self.p.kill(); self.p.wait(); shutil.rmtree(self.d, ignore_errors=True)

class Panel:
    """Escucha en IP:5005 y, si se quiere, se anuncia como la Pi (cada segundo en vez de cada 5)."""
    def __init__(self, ip, cmdr=None):
        self.ip, self.n, self.sigue = ip, 0, True
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.s.bind((ip, 5005)); self.s.settimeout(0.5); threading.Thread(target=self.oye, daemon=True).start()
        if cmdr: threading.Thread(target=self.anuncia, args=(cmdr,), daemon=True).start()
    def oye(self):
        while self.sigue:
            try: self.s.recvfrom(65535); self.n += 1
            except OSError: pass
    def anuncia(self, cmdr):
        a = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); a.bind((self.ip, 0))
        while self.sigue: a.sendto(f"ELITEPANEL-HOLA|v2.11b|{cmdr}".encode(), ("127.0.0.1", 5007)); time.sleep(1)
    def cuenta(self, seg=2): n = self.n; time.sleep(seg); return self.n - n
    def fin(self): self.sigue = False; time.sleep(0.6); self.s.close()

print("--- todo bien")
p = Panel("127.0.0.1", "ORTEM ED DER"); x = Sender(); time.sleep(5)
di("envía y lo dice", p.cuenta() > 4 and x.est().get("ok") and x.est()["ip"] == "127.0.0.1" and x.est()["panel"], (x.est(), x.log()))
di("no se queja de nada", "NO ENV" not in x.log(), x.log())
f = os.path.join(x.j, "Status.json"); t = time.time()
while time.time() - t < 2: open(f, "w").write(ST[:40]); time.sleep(0.05)
open(f, "w").write(ST); time.sleep(1.5); di("un Status.json a medio escribir 2 s no molesta", "NO ENV" not in x.log() and x.est()["ok"], x.log())
os.remove(f); time.sleep(5); e = x.est(); di("sin Status.json: lo dice en 3 s con la carpeta", "NO ENVÍO · NO ENCUENTRO EL JUEGO EN: " + x.j in x.log() and not e["ok"] and x.j in e["txt"], (e, x.log()))
time.sleep(3); di("y lo dice una sola vez", x.log().count("NO ENVÍO") == 1, x.log())
open(f, "w").write(""); time.sleep(5); open(f, "w").write(ST); time.sleep(2)
di("al volver el juego: ENVIANDO OTRA VEZ", "ENVIANDO OTRA VEZ" in x.log() and x.est()["ok"], x.log()); x.fin()
x = Sender(juego=False); time.sleep(6); di("carpeta del juego mal puesta (lo del 18/12): lo dice", "NO ENCUENTRO LA CARPETA DEL JUEGO: " + x.j in x.log() and not x.est()["ok"], x.log())
x.pon_juego(); time.sleep(3); di("y si aparece, envía", x.est()["ok"] and p.cuenta() > 4, x.log()); x.fin()

print("--- la red")
CAE = """_so = sock
class _Cae:
    def sendto(self, d, a):
        if os.path.exists("sinred"): raise OSError(10051, "red inaccesible")
        return _so.sendto(d, a)
sock = _Cae()"""
x = Sender(extra=CAE); time.sleep(5); open(os.path.join(x.d, "sinred"), "w").close(); time.sleep(6)
di("se cae la red: SIN RED y no se cierra", "NO ENVÍO · SIN RED hacia 127.0.0.1" in x.log() and not x.est()["ok"] and x.vivo(), x.log())
os.remove(os.path.join(x.d, "sinred")); time.sleep(2); di("vuelve la red: ENVIANDO OTRA VEZ", "ENVIANDO OTRA VEZ" in x.log() and x.est()["ok"] and p.cuenta() > 4, x.log()); x.fin()
if shutil.which("unshare") and os.geteuid() == 0:
    x = Sender(ip="192.168.1.183", envuelve=("unshare", "-n")); time.sleep(7)
    di("PC sin red al arrancar: no se cierra (antes sí) y lo dice", x.vivo() and "SIN RED hacia 192.168.1.183" in x.log(), x.log()); x.fin()

print("--- un fallo del programa")
x = Sender(extra='def check_ops():\n    if time.time() - HOLA_T0 > 3: raise KeyError("prueba")'); time.sleep(10)
di("lo enseña una vez (antes 4 por segundo) y dice que no envía", x.log().count("Traceback") == 1 and "KeyError" in x.est().get("txt", "") and not x.est()["ok"], x.log()); x.fin(); p.fin()

print("--- encontrar la Pi (AUTO)")
mia = "127.0.0.2"; s_ = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s_.connect(("192.0.2.1", 9)); red = s_.getsockname()[0].rsplit(".", 1)[0]; s_.close()
x = Sender(ip="AUTO", casas=["10.99.99.9", red + ".77"]); time.sleep(3)
di(f"empieza por la IP conocida de esta red ({red}.77)", f"Enviando a {red}.77 5005 (AUTO)" in x.log(), x.log())
k = Panel("127.0.0.3", "KORZO"); time.sleep(12); di("otro panel de otro comandante: ni caso", x.est().get("ip") == red + ".77" and k.cuenta() == 0, (x.est(), x.log()))
m = Panel(mia, "ORTEM ED DER"); time.sleep(4); di("la Pi con otra IP: se cambia sola a la tuya", x.est().get("ip") == mia and m.cuenta() > 4 and k.cuenta() == 0 and "PANEL ENCONTRADO en 127.0.0.2" in x.log(), (x.est(), x.log())); x.fin()
x = Sender(ip="AUTO"); time.sleep(4); di("sin IP conocida: encuentra la tuya aunque esté también la otra", x.est().get("ip") == mia and k.cuenta() == 0, (x.est(), x.log())); x.fin(); m.fin()
x = Sender(ip="AUTO"); time.sleep(5); di("sin la tuya: mientras tanto lo dice", "BUSCANDO EL PANEL EN LA RED" in x.log() and k.cuenta() == 0, x.log())
time.sleep(9); di("y a los 12 s usa el único que hay", x.est().get("ip") == "127.0.0.3" and k.cuenta() > 4, (x.est(), x.log())); x.fin()
x = Sender(ip="AUTO", casas=["10.99.99.9"]); k.fin(); time.sleep(13); di("nadie se anuncia y otra red: a los 10 s prueba con la conocida", x.est().get("ip") == "10.99.99.9", (x.est(), x.log())); x.fin()
m = Panel(mia, "ORTEM ED DER"); x = Sender(ip="192.168.250.9"); time.sleep(6)
di("IP fija: no se cambia sola, pero avisa si no es de esta red", x.est().get("ip") == "192.168.250.9" and "OJO: 192.168.250.9 no es de la red de este PC" in x.log(), (x.est(), x.log())); x.fin(); m.fin()
print("PRUEBA OK" if not fallos else f"PRUEBA CON {fallos} FALLOS"); os._exit(1 if fallos else 0)
