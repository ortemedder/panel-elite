#!/usr/bin/env python3
"""Capturas de la v2.9 (VISION IA). Uso: python3 capturar_autosalto_v29.py PANEL.py SALIDA"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturar_autosalto_v28.py")).read()
     .replace('print("ok")', '').replace('foto(st, "230_apagado_v27")', ''))
P.cfg.setdefault("ev", {})["asruta"] = True
st3 = dict(st, fase="Alineando", vision=7)
P._as_medir(st3); foto(st3, "230_vision_7")
foto(dict(st, fase="Saltando"), "230_vision_sin_dato")
P.cfg["ev"]["asvision"] = False; foto(st3, "230_vision_apagado")
print("ok")
