#!/usr/bin/env python3
"""Capturas de la v2.8 (AUTOSALTO: proceso y ruta). Uso: python3 capturar_autosalto_v28.py PANEL.py SALIDA"""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGV = list(sys.argv)
import cargar
C = cargar.C; T0 = C.T0
P = cargar.cargar(os.path.abspath(ARGV[1])); pg = P.pygame
out = os.path.abspath(ARGV[2]); os.makedirs(out, exist_ok=True)
P.save_cfg = lambda *a, **k: None
d0 = C.datos(P)
cls = ["K", "M", "L", "DA", "F", "M", "T", "Y", "L", "M", "N", "G"]
d0.update(system="Grea Bloae JI-Q d6-104", curstar="A",
          route=[[f"Grea Bloae XX-{i} b{i}-{i}", c] for i, c in enumerate(cls)], routen=124)
st = {"v": "v0.85", "salto": 54, "total": 178, "dest": "Grea Bloae JI-Q d6-104", "clase": "A", "fase": "Repostando",
      "proc": 2, "repostajes": 3, "recogido": 233, "fuel": 30.0, "cap": 128.0, "temp": 52, "saltos": 54, "dist": 4448,
      "seg": 3358, "gasto": 330.0}
P.AS["log"].extend(["13:03:32 Escaner hecho", "13:03:32 Sistema Grea Bloae JI-Q d6-104: 16 cuerpos",
                    "13:03:36   guinada: brillo 61 77 70 70 -> me quedo en el paso 0",
                    "13:03:38   cabeceo: brillo 66 30 14 10 -> me quedo en el paso 3",
                    "13:03:38 Repostando hasta el 100 % (max 150 s)..."])
def foto(st_, nom, now=T0):
    P.BIG["w"], P.BIG["h"] = 1280, 800
    P.AS["st"], P.AS["t"] = st_, now
    S = pg.Surface((1280, 800)); P.state["data"] = d0; P.state["rx"] = now
    P.ui.update(view=230, alert=None, idle_on=False); P.xa["a"] = None
    P.lienzo_dibuja(S, P.lz_panel_dibuja, 230, d0, 0, now, True)
    pg.image.save(S, os.path.join(out, nom + ".png"))
for _ in range(4):   # medias de la fase Repostando ~40 s
    P.AS_FT.update(fase="Repostando", t0=T0 - 40); P._as_medir(dict(st, fase="Saltando"))
P._as_medir(st); P.AS_FT["t0"] = T0 - 12
foto(st, "230_repostando")
st2 = dict(st, proc=1, fase="Alineando", fuel=110.0)
P._as_medir(st2); foto(st2, "230_normal_prevision")
P.AS_FT.update(fase="Repostando", t0=T0 - 120); foto(st, "230_atascado")
P.cfg.setdefault("ev", {})["asruta"] = False; foto(st, "230_apagado_v27")
print("ok")
