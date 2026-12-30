# Panel v2.13b (parte 82) · arreglos de la v2.13 · solo cambia el panel (sigue el sender v1.0b28)
#   1) PESTAÑAS DEL MENÚ en la HDMI (arreglo en la parte 65): desde la v2.4b1 no se abrían HOTSPOTS, PORTANAVES, CALCULADORA,
#      MAPA, FLOTA, CAZA, BGS ni AMIGOS. La barra medía la pestaña con la letra grande y el toque, con la de 480x320.
#   2) CONSUMO (AJUSTES > PANTALLA): en el MENÚ, los datos de la Pi van en una columna a la izquierda de la rueda, sin pisarla;
#      el combustible, el rayo de baja tensión y las pestañas les hacen sitio (parte 65). Apagado, la barra queda como antes.
# Con esta versión va la ventana del sender (control_sender.pyw) que enseña siempre la versión junto a la IP.

PERF_COL_X, PERF_COL_R = 1062, 1160                    # la columna, en el lienzo de 1280x800 (la rueda empieza en 1170)

_perf_side_v213b = perf_side

def perf_side(S):
    if LZ.get("pv") is None:                           # avisos y pantallas sin la barra nueva: como antes
        return _perf_side_v213b(S)
    s = lienzo_escala()[0]
    k = ("pcol", round(22 * s))
    f = BIG.get(k) or BIG.setdefault(k, pygame.font.Font(None, k[1]))
    for i, (t, col) in enumerate(perf_parts()):
        q = lz_real((PERF_COL_X, 7 + 19 * i, PERF_COL_R - PERF_COL_X, 19))
        put(S, f, t, (q.right, q.y), col, anchor="topright")

CHANGES.append(("2.13b", "Arreglos: pestañas del MENÚ que no se abrían en la HDMI (HOTSPOTS, PORTANAVES, CALCULADORA, MAPA, FLOTA, CAZA, BGS y AMIGOS); los datos de la Pi (CONSUMO) van a la izquierda de la rueda, sin pisarla; la ventana del sender enseña siempre su versión junto a la IP"))
PANEL_VER = "v2.13b · 30/12/2026 08:00"
