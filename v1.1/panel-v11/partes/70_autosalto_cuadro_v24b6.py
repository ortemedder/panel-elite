# Panel Elite v2.4 · parte 70: v2.4b6 — AUTOSALTO en el tablero de 4 cuadros 
#   Con el autosalto en marcha, el cuadro 3 del tablero (abajo a la izquierda) pasa a ser AUTOSALTO: salto N/M,
#   las dos medias de tiempo (con y sin repostajes) y el registro que va entrando. Al parar o sin señal vuelve el
#   cuadro de siempre; en COMBATE no se pone. Sin CPU extra (usa lo que ya llega por el puerto 47805).

def lc_autosalto(L, d, flags, now):
    st = AS["st"] or {}
    txt, col, _act = as_estado(now)
    x0, x1 = 14, CW0 - 14
    put(L, F["btn"], txt, (x0, 6), col)
    put(L, F["small"], st.get("fase") or "", (x0 + 190, 10), ORANGE, 300)
    n, tot = st.get("salto") or 0, st.get("total") or 0
    put(L, F["btn"], f"{n}/{tot}" if tot else "—", (x1, 6), WHITE, anchor="topright")
    y = 44
    pygame.draw.line(L, DIM, (x0, y), (x1, y)); y += 6
    ns, seg = st.get("saltos") or 0, st.get("seg") or 0
    m1 = f"{seg / ns:.0f} s" if ns else "—"
    m2 = f"{AS_SR['suma'] / AS_SR['cuenta']:.0f} s" if AS_SR["cuenta"] else "—"
    mid = CW0 // 2
    for cx, val, lab in ((x0, m1, "MEDIA POR SALTO"), (mid + 6, m2, "SIN REPOSTAR")):
        put(L, F["tiny"], lab, (cx, y), DIM)
        put(L, F["num"], val, (cx, y + 18), BLUE if val != "—" else DIM)
    pygame.draw.line(L, DIM, (mid - 6, y), (mid - 6, y + 82))
    y += 92
    pygame.draw.line(L, DIM, (x0, y), (x1, y)); y += 6
    lineas = list(AS["log"])[-7:]
    if not lineas:
        put(L, F["small"], "esperando el registro del autosalto", (x0, y), DIM)
    hm = F["mono"].get_height() + 5
    for i, ln_ in enumerate(lineas):
        c_ = WHITE if i == len(lineas) - 1 else (150, 150, 150)
        if "[PANEL]" in ln_ or "[PC]" in ln_:
            c_ = BLUE
        put(L, F["mono"], ln_, (x0, y + i * hm), c_, x1 - x0)

LZ_CELDA[231] = lc_autosalto
MENU.setdefault(231, "AUTOSALTO")

_lz_celdas_v24b6 = lz_celdas

def lz_celdas(d, flags, now, mode):
    cells = _lz_celdas_v24b6(d, flags, now, mode)
    if as_estado(now)[2] and len(cells) >= 3 and not str(mode).startswith("COMBATE"):
        cells[2] = 231
    return cells

CHANGES.append(("2.4b6", "AUTOSALTO en el tablero de 4 CUADROS: con el autosalto en marcha, el cuadro 3 enseña el salto, las dos medias de tiempo (con y sin repostar) y el registro que va entrando"))
PANEL_VER = "v2.4b6 · 06/12/2026 12:15"
