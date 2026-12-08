#!/usr/bin/env python3
"""Captura del MAPA de EXOBIOLOGÍA con especies terminadas (v2.6b).  Uso: python3 capturar_exobio_v26b.py PANEL.py SALIDA"""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capturar_combate_v22 as CC
import capturar_pie_v22 as CP
import capturar_exobio_v22 as CE
T0 = CC.T0

def capturar(panel, salida):
    P = CC.cargar.cargar(panel); pg = P.pygame
    os.makedirs(salida, exist_ok=True)
    P.cfg["mina2"] = "2"
    d, ll = CE.datos(P)
    CP.pistas(P, d)
    def pintar(S, dd, now):
        P.LZ["cel"] = {}; S.fill((0, 0, 0)); P.BIG["rects"] = []; P.LZ["lleno"] = "tablero"; P.cfg["hdmi"] = "tablero"
        P.fight["t"] = 0
        return P.lz_tablero(S, dd, dd["Flags"], now)
    hechas = [{"sp": "Bacterium Aurasus", "pts": [ll(-700, -300), ll(-400, -450), ll(-150, -250)]},
              {"sp": "Stratum Tectonicas", "pts": [ll(500, -500), ll(800, -200), ll(650, 150)]}]
    d["bio"].update(step=1, pts=[ll(-560, 600)], hechas=hechas, done=["Bacterium", "Stratum"])
    S = CC.preparar(P, d, (1280, 800)); pintar(S, d, T0 + 30)
    pg.image.save(S, os.path.join(salida, "exobio_hechas.png"))
    fin = copy.deepcopy(d); fin["bio"].update(step=3, pts=[], hechas=hechas + [{"sp": "Osseus Discus",
                                               "pts": [ll(-560, 600), ll(620, 520), ll(0, 0)]}])
    S = CC.preparar(P, fin, (1280, 800)); pintar(S, fin, T0 + 90); pg.image.save(S, os.path.join(salida, "exobio_hechas3.png"))
    P.cfg.setdefault("ev", {})["biohechas"] = False
    S = CC.preparar(P, fin, (1280, 800)); pintar(S, fin, T0 + 95); pg.image.save(S, os.path.join(salida, "exobio_apagado.png"))
    print("versión", P.PANEL_VER, P.SENDER_REQ, "biohechas en ALERTAS:", any(k == "biohechas" for k, _ in P.EV_LIST))

if __name__ == "__main__":
    capturar(os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]))
