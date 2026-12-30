#!/usr/bin/env python3
"""Toca todas las pestañas del MENÚ de la HDMI, desde cada pantalla, y mira que se abra la que toca (v2.13b). También, que los
datos de la Pi (CONSUMO) no pisen la rueda, el combustible ni las pestañas. Uso: python3 probar_pestanas_v213b.py PANEL.py [FOTOS]
Se pinta con render_big_panel (pone LZ["pv"]): con lienzo_dibuja a secas los toques van por el camino antiguo."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); ARG = list(sys.argv)
import cargar, capturar_hdmi_b10 as hdmi
P = cargar.cargar(ARG[1]); pg, T0 = P.pygame, cargar.C.T0
P.hs_al_dia = lambda: None; P.save_cfg = lambda: None
rel = [T0]; P.time.time = lambda: rel[0]
d = hdmi.datos_b10(P); d.update(starpos=[-10.0, 0.0, -90.0], fuelcap=128.0); d["Fuel"] = {"FuelMain": 128.0, "FuelReservoir": 1.0}
P.state["data"] = d; P.cfg["hdmi"] = "panel"
P.PERF.update(cpu=100.0, temp=100.0, ram=100.0, mhz=1800.0, fps=30.0)          # los textos más anchos
def pinta(v, perf, solo=False):
    rel[0] += 30.25; P.state["rx"] = rel[0]; P.cfg["perf"] = perf
    P.ui.update(view=v, alert=None, idle_on=False); P.ui["shipcard"] = 0; P.xa["a"] = None
    S = pg.Surface((P.BIG["w"], P.BIG["h"])); P.render_big_panel(S); return S
mal, n, ch = [], 0, 0
for tam in ((1280, 800), (960, 600)):
    P.BIG["w"], P.BIG["h"] = tam
    for rayo in (False, True):
        P.power["now"] = rayo
        for perf in (False, True):
            for g in P.TABS:
                for v, nv in g:
                    for i, (t, nom) in enumerate(g):
                        S = pinta(v, perf)
                        if P.LZ.get("pv") != v: mal.append((tam[0], nv, "sin barra nueva")); break
                        h = [r for r, a in P.LZ["phits"] if a[0] == "old" and r.y == 57]
                        if len(h) != len(g): mal.append((tam[0], nv, "pestañas", len(h), len(g))); break
                        s, ox, oy = P.lienzo_escala()
                        P.big_tap((ox + h[i].centerx * s) / tam[0], (oy + h[i].centery * s) / tam[1]); n += 1
                        if P.ui["view"] != t: mal.append((tam[0], nv, "->", nom, "sale", P.ui["view"]))
                    if perf:                                  # el hueco de la columna, sin CONSUMO dibujado, tiene que estar negro
                        q = P.lz_real((P.PERF_COL_X, 0, P.PERF_COL_R - P.PERF_COL_X, P.LZ_TOP - 6)); ps = P.perf_side
                        P.perf_side = lambda S_: None; S0 = pinta(v, True); P.perf_side = ps
                        if pg.mask.from_threshold(S0.subsurface(q), (0, 0, 0), (1, 1, 1)).count() != q.w * q.h: mal.append((tam[0], nv, "algo pisa la columna"))
                        rel[0] -= 30.25; S1 = pinta(v, True)  # lo que añade CONSUMO, dentro de la columna y de la barra
                        A, B = S0.copy(), S1; m = pg.mask.from_threshold(B, (0, 0, 0), (1, 1, 1), A)
                        m.invert(); b = m.get_bounding_rects(); ch += 1
                        fuera = [x for x in b if x.y < q.bottom and x.right > q.x - 4 and x.x < q.right + 3 and not q.inflate(2, 2).contains(x)]
                        if fuera: mal.append((tam[0], nv, "la columna se sale", fuera[:2]))
    if len(ARG) > 2:
        os.makedirs(ARG[2], exist_ok=True); P.power["now"] = True
        for v in (10, 3, 11, 8, 100, 240):
            for perf in (True, False):
                S = pinta(v, perf)
                if perf or v == 10: pg.image.save(S.subsurface((0, 0, tam[0], int(110 * tam[0] / 1280))), os.path.join(ARG[2], f"barra_{v}_{tam[0]}_{'con' if perf else 'sin'}.png"))
print(f"{n} toques y {ch} columnas · mal: {len(mal)}"); [print("  ", m) for m in mal[:30]]
os._exit(bool(mal))
