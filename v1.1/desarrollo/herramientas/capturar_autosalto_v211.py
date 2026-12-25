#!/usr/bin/env python3
"""Capturas de la v2.11 (AUTOSALTO: viajes y rutas). Uso: python3 capturar_autosalto_v211.py PANEL.py SALIDA"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturar_autosalto_v210.py")).read()
     .replace('print("ok")', '')
     .replace('foto(nuevo, "230_v210_neutrones")', '').replace('foto(n2, "230_v210_repostar_pausa")', '')
     .replace('foto(dict(st, fase="Alineando"), "230_v210_autosalto_viejo")', '')
     .replace('foto(nuevo, "230_v210_sin_sistema_ni_delante")', '').replace('foto(nuevo, "230_v210_apagada_v29")', ''))
P.cfg["ev"].update(assis=True, asdelante=True, asnueva=True, asspansh=True, asviaje=True)
import random
random.seed(3)
sis = ["Flyoo Groa SO-Z e0", "Flyoo Groa AB-U d4-56", "Chreeseau PR-N d6-63", "Freetua MF-L d9-27",
       "Chreesee OX-L d7-45", "Freetua GS-H d11-30", "Plae Broo BH-D d12-55", "Plae Broo OI-B d13-22",
       "Footaae AA-A d24", "Plooe Broo IN-B d13-10", "Flyai Gruia NZ-D d13-5", "Prue Groa ZQ-C d30",
       "Prue Groa TP-V d3-2", "Prue Groa DH-S d5-35"]
filas = []
for i, s_ in enumerate(sis):
    vj = "2026-12-13 21:02" if i < 6 else "2026-12-14 15:16"
    filas.append([vj, f"{15 + i // 6}:{(i * 7) % 60:02d}:12", s_, "N" if i % 4 else "K", round(400 + random.random() * 100, 1),
                  60 + int(random.random() * 90), 80 - i * 3, 1 if i % 4 == 0 else 0, 1 if i % 4 else 0, 1 if i == 9 else 0])
via = [f for f in filas if f[0] == "2026-12-14 15:16"]
def res(fs, ses):
    return {"n": len(fs), "al": sum(f[4] for f in fs), "seg": sum(f[5] for f in fs), "inicio": fs[0][0], "ses": ses,
            "tps": 2.41, "rep": sum(f[7] for f in fs), "sob": sum(f[8] for f in fs), "fal": sum(f[9] for f in fs),
            "repd": 1, "ult": [fs[-1][1], fs[-1][2]]}
rid = "Flyoo Groa XW-W c4-15 -> Byoi Aowsy XK-M d8-6 (14-12 15:48)"
av = {"t": T0, "rid": rid, "fin": None,
      "ruta": {"src": "Spansh", "n": 61, "h": 14, "ahora": sis[-1], "desvio": False, "sig": "Preou Bra RR-N d6-4",
               "dest": "Byoi Aowsy XK-M d8-6"},
      "viaje": {"res": res(via, 1), "filas": via}, "toda": {"res": res(filas, 2), "filas": filas}}
d0["asviaje"] = av
P.cfg["as_tab"] = "vuelo"; foto(nuevo, "230_v211_vuelo_barra")
P.cfg["as_tab"] = "viaje"; P.cfg["as_modo"] = "viaje"; foto(nuevo, "230_v211_viaje")
P.cfg["as_modo"] = "toda"; foto(nuevo, "230_v211_toda_la_ruta")
av2 = dict(av, fin={"dest": "Byoi Aowsy XK-M d8-6", "hora": "18:40:02", "seg": 9123},
           ruta=dict(av["ruta"], h=61, ahora="Byoi Aowsy XK-M d8-6", sig=None))
d0["asviaje"] = av2; P.cfg["as_modo"] = "viaje"; foto({}, "230_v211_terminado_parado")
d0["asviaje"] = dict(av, ruta={"src": "juego", "n": 412, "h": 155, "ahora": "Sol", "sig": "Alpha Centauri",
                               "dest": "Colonia", "desvio": False})
foto(nuevo, "230_v211_ruta_juego_larga")
P.cfg["as_tab"] = "vuelo"; foto(nuevo, "230_v211_vuelo_ruta_larga")
d0.pop("asviaje"); P.cfg["as_tab"] = "viaje"; foto({}, "230_v211_sin_sender_nuevo")
P.cfg["ev"]["asviaje"] = False; foto(nuevo, "230_v211_apagado_como_v210")
print("ok")
