#!/usr/bin/env python3
"""Capturas de la v2.10 (AUTOSALTO: más info). Uso: python3 capturar_autosalto_v210.py PANEL.py SALIDA"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturar_autosalto_v28.py")).read()
     .replace('print("ok")', '').replace('foto(st, "230_apagado_v27")', '')
     .replace('foto(st, "230_repostando")', '').replace('foto(st2, "230_normal_prevision")', '')
     .replace('foto(st, "230_atascado")', ''))
P.cfg.setdefault("ev", {})["asruta"] = True
d0.update(system="Col 285 Sector RI-T c3-12", curstar="N",
          route=[[f"Col 285 Sector XY-{i} b{i}-3", c] for i, c in enumerate(["N", "K", "N", "M", "N", "F", "N", "N", "G"])])
t = [52, 61, 55, 140, 58, 49, 63, 57, 96, 60, 54, 48, 59, 150, 62, 58, 111, 53, 57, 55]
hist = [[v, 1 if i in (3, 13) else 0, 1 if i == 16 else 0] for i, v in enumerate(t)]
nuevo = dict(st, v="v2.0 beta 4", salto=37, total=112, dest="Col 285 Sector XY-0 b0-3", clase="N", fase="Proceso 5: cargando",
             proc=5, fuel=79.4, cap=128.0, temp=88, saltos=36, dist=2088, seg=2592, gasto=96.0, vision=7,
             pausa=False, pausa_p=False, neu=True, rep_on=True, sobre=4, sobre_rep=18, rep_cada=25, **{"del": "libre"},
             mira_e=3.5, mira_a=0.0, hist=hist, media=72.0, media_sr=58.0, mejor=48.0, peor=150.0,
             sis=[34, 0, 1, 2, 1], dis=[3, 8, "diario"], duda=["13:49:31", 12, -4, False],
             sp={"n": 52, "h": 14, "sig": "Col 285 Sector XY-Z b14-3"})
P.AS["log"].clear()
P.AS["log"].extend(["13:49:31 VISION: el detector normal no la ve; leo con el modelo (cabeceo +12, guinada -4). Usos: 7",
                    "13:51:02 Cronometro: este salto 0:57  |  media 1:12  |  sin repostar 0:58",
                    "13:51:40 PROCESO 5 (estrella de neutrones N): busco la punta azul del chorro",
                    "13:52:10 Dentro del azul (84 % del centro): me paro y espero la sobrecarga"])
P._as_medir(nuevo); P.AS_FT["t0"] = T0 - 12
foto(nuevo, "230_v210_neutrones")
n2 = dict(nuevo, proc=2, fase="Repostando", **{"del": "ESTRELLA"}, pausa_p=True, sis=[12, 2, 0, 0, 0], dis=[0, 4, "manual"],
          duda=None, sp=None, clase="K", neu=False, sobre=0)
foto(n2, "230_v210_repostar_pausa")
foto(dict(st, fase="Alineando"), "230_v210_autosalto_viejo")
P.cfg["ev"].update(assis=False, asdelante=False); foto(nuevo, "230_v210_sin_sistema_ni_delante")
P.cfg["ev"].update(assis=True, asdelante=True, asnueva=False); foto(nuevo, "230_v210_apagada_v29")
print("ok")
