#!/usr/bin/env python3
"""Capturas de la v2.12 (AUTOSALTO: motivo, llegada y tiempos). Uso: python3 capturar_autosalto_v212.py PANEL.py SALIDA [asviaje.json]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); ARGS = list(sys.argv)
_s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "capturar_autosalto_v211.py")).read()
exec(_s[:_s.index('P.cfg["as_tab"] = "vuelo"; foto(nuevo')])        # los mismos datos de prueba, sin sus capturas
P.cfg["ev"].update(asmotivo=True, asfases=True, asparada=True)
if len(ARGS) > 3:
    av = json.load(open(ARGS[3], encoding="utf-8"))
av["t"] = T0 - 40
av["ruta"]["falta"] = {"n": 71, "s": 11000, "u": 160, "l": T0 - 40}
av.update(par=None, cfg={"ver": "v2.0 beta 155", "rep": 30})
d0["asviaje"] = av
def fin(tipo, mot="", hace=95): av["par"] = {"t": T0 - hace, "tipo": tipo, "mot": mot, "sis": "Eoch Hypai FB-U d4-1"}
def f(nom, tab="vuelo", modo="viaje", fase="Alineando", acaba=False, **k):
    st_ = dict(nuevo, v="v2.0 beta 155", fase=fase, fin=acaba, **k)
    P._as_medir(st_); P.AS_FT["t0"] = T0 - 95; P.cfg.update(as_tab=tab, as_modo=modo); P.xa["a"] = None; P.ui["alert"] = None
    foto(st_, "230_v212_" + nom); return st_
P.A12F.update(rid=av["rid"], sal=36, seg=2592, viaje={"En la N": 1480, "Alinear": 610, "Saltar": 402, "Apartarse": 268, "Repostar": 190, "Trazar ruta": 95}, nv=36,
              ruta={"En la N": 9100, "Alinear": 5300, "Saltar": 2200, "Repostar": 1900, "Escapar": 300}, nr=96, t=0.0)
f("vuelo"); f("vuelo_fase_larga", fase="Buscando repostable en el mapa"); f("vuelo_espera_ruta", fase="Esperando ruta a mano")
f("vuelo_aebe", clase="AeBe", proc=1); f("viaje", "viaje"); f("toda", "viaje", "toda"); f("vuelo_pausa", pausa=True)
fin("problema", "No consigo alinear"); f("problema", fase="Terminado", acaba=True); f("problema_viaje", "viaje", fase="Terminado", acaba=True); f("problema_toda", "viaje", "toda", fase="Terminado", acaba=True)
fin("problema", "la ruta ha quedado hacia otra estrella y no consigo trazar la de Dryoi Hypai XO-X d2-12", 90000)
f("problema_largo", fase="Parado", acaba=True); f("problema_largo_viaje", "viaje", fase="Parado", acaba=True)
fin("parado"); f("parado", fase="Parado", acaba=True); f("parado_viaje", "viaje", fase="Parado", acaba=True)
fin("destino", "Eoch Hypai FB-U d4-1"); f("destino", fase="Destino alcanzado", acaba=True); f("destino_viaje", "viaje", fase="Destino alcanzado", acaba=True)
fin("problema", "el juego se ha cerrado; sigo cuando vuelva"); P.cfg.update(as_tab="vuelo"); foto(None, "230_v212_panel_reiniciado")
av["par"] = None; P.AS["log"].append("19:27:02 No consigo alinear. Paro."); P.AS["log"].append("19:27:05 Fin: 7 saltos."); f("sender_viejo", fase="Terminado", acaba=True)
P.AS["log"].clear(); f("sin_motivo", fase="Terminado", acaba=True)
P.A12F.update(viaje={}, nv=0, ruta={}, nr=0); f("sin_tiempos", "viaje")
av["ruta"] = {"src": "juego", "n": 412, "h": 155, "ahora": "Sol", "sig": "Alpha Centauri", "dest": "Colonia", "desvio": False, "falta": {"n": 257, "s": 90000, "u": 60, "l": T0 - 5}}
f("ruta_juego"); f("ruta_juego_viaje", "viaje")
P.cfg["ev"].update(asmotivo=False, asfases=False); fin("problema", "No consigo alinear"); f("apagado", fase="Terminado", acaba=True); f("apagado_viaje", "viaje", fase="Terminado", acaba=True)
print("ok")
