#!/usr/bin/env python3
"""Mide el bucle de verdad del panel con el autosalto en marcha: CPU, imágenes de la HDMI y retraso al cambiar de fase.
Uso: python3 medir_v214.py PANEL.py menu|tablero [apagado]   (el juego cambia 4 veces por segundo y el autosalto manda 1)"""
import os, sys, time, json, zlib, socket, threading
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
RT, ARG = time.time, list(sys.argv)
sys.argv = [ARG[0], ARG[1], "/tmp/medir_v214"]; os.makedirs("/tmp/medir_v214", exist_ok=True)
s = open(os.path.join(AQUI, "capturar_autosalto_v211.py"), encoding="utf-8").read()
exec(s[:s.index('P.cfg["as_tab"] = "vuelo"; foto(nuevo')])
time.time = RT
P.WD_SECS = 1e12; P.find_fb = lambda: ("/dev/null", 16, P.W * 2)
P.make_sounds = P.play_inicio = P.load_cfg = P.save_cfg = lambda: None
P.fac_watch = lambda now: None
for n in ("touch_loop", "touch_loop2", "mouse_loop", "obs_loop"): setattr(P, n, lambda: None)
class FB:
    def seek(self, *a): pass
    def write(self, b): pass
P.BIG.update(w=1280, h=800, stride=2560, fb=FB(), dev="/x", last=None, surf=pg.Surface((1280, 800), 0, 32),
             s16=pg.Surface((1280, 800), 0, 16, (0xF800, 0x07E0, 0x1F, 0)), cell=pg.Surface((P.W, P.H), 0, 32))
P.cfg.update(bigfps="AUTO", hdmi="panel" if ARG[2] == "menu" else "tablero", stream=False)
P.cfg.setdefault("ev", {}).update(cpuahorro=True, cpureposo=True, asrapido="apagado" not in ARG)
P.ui.update(view=230 if ARG[2] == "menu" else 0, alert=None, idle_on=False)
P.MFIX["on"] = False; P.HDMIF["t"] = RT() + 1e6; P.ui["fijo"] = True
d = dict(d0, sver=P.SENDER_REQ); d["Flags"] = 16 | (1 << 24)
fs = {"n": 0, "ret": [], "fase": None, "t": 0.0}
_rb = P.big_frame
def big_frame():
    r = _rb(); fs["n"] += 1
    f = (P.AS["st"] or {}).get("fase")
    if f != fs["fase"]:
        fs["fase"] = f; fs["ret"].append(RT() - fs["t"])
    return r
P.big_frame = big_frame
sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); base = dict(nuevo)
threading.Thread(target=P.main, daemon=True).start(); time.sleep(1.5)
def tramo(seg):
    t0 = RT(); i = 0; c0 = None
    while RT() - t0 < seg:
        if ARG[2] == "menu": P.ui["view"] = 230
        P.ui["alert"] = None; dict.__setitem__(P.xa, "a", None)
        dd = dict(d, pcnow=RT(), Fuel={"FuelMain": 60 + (i % 50) / 10, "FuelReservoir": 0.5}); i += 1
        sk.sendto(b"Z" + zlib.compress(json.dumps(dd, default=str).encode(), 6), ("127.0.0.1", P.UDP_PORT))
        if i % 4 == 2:
            k = i // 4
            fa = ("Alineando", "Saltando", "Apartando la estrella")[k // 3 % 3]
            if fa != base.get("fase"): fs["t"] = RT()
            base.update(fase=fa, t=RT(), temp=60 + k % 5)
            sk.sendto(("AS2 " + json.dumps(base)).encode(), ("127.0.0.1", 47805))
        time.sleep(0.25)
tramo(3); fs.update(n=0, ret=[]); c0, t0 = time.process_time(), RT()
tramo(20); c, dt = time.process_time() - c0, RT() - t0
r = [x for x in fs["ret"] if 0 <= x < 3]
print(f"{ARG[2]:8s} CPU {100 * c / dt:5.2f} %   HDMI {fs['n'] / dt:4.1f}/s   cambio de fase: media {1000 * sum(r) / max(1, len(r)):.0f} ms, peor {1000 * max(r or [0]):.0f} ms")
os._exit(0)
