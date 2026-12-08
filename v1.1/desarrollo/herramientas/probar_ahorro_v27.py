#!/usr/bin/env python3
"""Prueba del AHORRO CPU (v2.7): bucle principal real con paquetes UDP de prueba.  Uso: python3 probar_ahorro_v27.py PANEL.py"""
import os, sys, time, json, zlib, socket, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
RT = time.time
import capturar_combate_v22 as CC
P = CC.cargar.cargar(os.path.abspath(sys.argv[1]))
time.time = RT                                     # el cargador congela la hora: aquí hace falta la de verdad
P.WD_SECS = 1e12
P.find_fb = lambda: ("/dev/null", 16, P.W * 2)
P.make_sounds = P.play_inicio = lambda: None
P.load_cfg = lambda: None
P.save_cfg = lambda: None
for n in ("touch_loop", "touch_loop2", "mouse_loop", "obs_loop"):
    setattr(P, n, lambda: None)
P.cfg.update(bigfps="AUTO", hdmi="tablero", stream=False)
d = CC.datos(P); d["Flags"] = 1 | 8 | 16; d["target"] = None; d["sver"] = P.SENDER_REQ
P.cfg.setdefault("ev", {})["colcompra"] = False
sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
def enviar(dd):
    dd = dict(dd, pcnow=RT())
    sk.sendto(b"Z" + zlib.compress(json.dumps(dd).encode(), 6), ("127.0.0.1", P.UDP_PORT))
cuenta = {"render": 0}
_r = P.render
def render(s):
    cuenta["render"] += 1; return _r(s)
P.render = render
threading.Thread(target=P.main, daemon=True).start()
time.sleep(2)

def tramo(nombre, segs, cambia=False, toque=False):
    P.ui["alert"] = None; dict.__setitem__(P.xa, "a", None)          # avisos de los datos de prueba fuera
    P.OPT.update(t0=RT(), n=0, iguales=0, cambios=0, big=0, saltos=0, peq=0); cuenta["render"] = 0
    t = RT(); i = 0
    while RT() - t < segs:
        dd = dict(d); 
        if cambia:
            dd["Fuel"] = {"FuelMain": 10 + i}
        enviar(dd); i += 1
        if toque and i % 4 == 0:
            P.opt_toque()
        time.sleep(0.25)
    dt = RT() - t; n = P.OPT["n"] or 1
    print(f"{nombre:34s} HDMI {P.OPT['big'] / dt:4.1f}/s  panel {cuenta['render'] / dt:4.1f}/s  "
          f"iguales {P.OPT['iguales'] * 100 // n:3d} %  reposo {P.OPT['rep']}")
    return P.OPT['big'] / dt, cuenta['render'] / dt

res = {}
P.cfg.setdefault("ev", {}).update(cpuahorro=False, cpureposo=False)
res["off"] = tramo("SIN AHORRO, datos quietos", 6)
P.cfg["ev"].update(cpuahorro=True, cpureposo=True)
res["on"] = tramo("CON AHORRO, datos quietos", 6)
res["cambia"] = tramo("CON AHORRO, datos cambiando", 6, cambia=True)
res["toque"] = tramo("CON AHORRO, tocando", 6, toque=True)
P.OPT_REPOSO_S = 3; P.OPT_DESPIERTO_S = 0; P.OPT["tap"] = 0
res["rep"] = tramo("REPOSO (3 s para la prueba)", 8)
enviar(dict(d, Fuel={"FuelMain": 99})); time.sleep(0.5)
print("tras un dato nuevo, reposo:", P.OPT["rep"])
ok = (res["on"][0] < res["off"][0] * 0.6 and res["on"][1] < res["off"][1] * 0.6 and res["toque"][1] > 8
      and res["rep"][0] <= 1.3 and not P.OPT["rep"])
print("PRUEBA OK" if ok else "PRUEBA CON FALLOS")
