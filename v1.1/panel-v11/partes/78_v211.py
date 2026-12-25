# Panel v2.11 «AUTOSALTO: viajes y rutas» (parte 78) · necesita el sender v1.0b26 (autosalto.py no cambia)
# Lo mismo que la pestaña VIAJE del lanzador del autosalto, con los mismos archivos de su carpeta (registro_saltos.csv,
# ruta_spansh.csv, spansh_progreso.json, viaje_fin.json, ruta_id.json). El sender los lee como el lanzador: cada 3 s
# y solo si cambian, aunque el autosalto esté apagado, y los manda en «asviaje».
#   - BARRA DE SALTOS DE LA RUTA (como la del lanzador): una casilla por salto, verde hechos, amarilla el salto de
#     ahora, roja lo que falta; ruta de Spansh o, si no hay, la del juego. En EN VUELO va en el cuadro RUTA (en lugar
#     del punto N de M de Spansh) y en VIAJE en grande.
#   - Pestaña VIAJE (botón arriba): cartel VIAJE EN CURSO / VIAJE TERMINADO / RUTA, RESUMEN (saltos, al, tiempo,
#     al/h, al/salto, t/salto, repostajes, sobrecargas, fallos, reparados, sesiones) con ESTE VIAJE o TODA LA RUTA
#     (aunque reinicies el autosalto) y la lista SALTO A SALTO (el más nuevo arriba).
# ALERTAS > AUTOSALTO: VIAJES Y RUTAS (apagado = la pantalla de la v2.10 tal cual). Sin CPU extra en la Pi: solo se
# dibuja con la pantalla AUTOSALTO a la vista.

EV_LIST.append(("asviaje", "AUTOSALTO: VIAJES Y RUTAS"))
SENDER_OK = SENDER_REQ = "v1.0b26"
A11_SIN = "sin datos del lanzador: sender v1.0b26 y AUTOSALTO_PY bien puesto"

def a11_on():
    return a10_on("asviaje")

def a11_tab():
    return cfg.get("as_tab") if cfg.get("as_tab") in ("vuelo", "viaje") and a11_on() else "vuelo"

def a11_modo():
    return "toda" if cfg.get("as_modo") == "toda" else "viaje"

def _a11_acc(acc, X, Y):
    k = acc[1]
    tap_flash((230, "a11" + k))
    if k == "tab":
        cfg["as_tab"] = "vuelo" if a11_tab() == "viaje" else "viaje"
    elif k in ("viaje", "toda"):
        cfg["as_modo"] = k
    try:
        save_cfg()
    except Exception:
        pass

LZ_ACC["as11"] = _a11_acc

def a11_n(v, dec=1):
    return "—" if v is None else f"{v:.{dec}f}".replace(".", ",")

# --- barra de saltos de la ruta (como la del lanzador) ---------------------------------------------------------
def a11_barra(L, r, ru):
    """Una casilla por salto: verde hechos, amarilla el de ahora, roja lo que falta."""
    r = pygame.Rect(r)
    n, h = max(1, ru.get("n") or 1), max(0, ru.get("h") or 0)
    pygame.draw.rect(L, (40, 40, 40), r)
    cw = r.w / n
    VERDE_, AMAR_, ROJO_ = (67, 160, 71), (253, 216, 53), (198, 40, 40)
    if cw >= 4:
        for k in range(n):
            col = VERDE_ if k < h else AMAR_ if k == h else ROJO_
            x0_ = r.x + int(k * cw)
            x1_ = r.x + int((k + 1) * cw)
            pygame.draw.rect(L, col, (x0_, r.y, max(1, x1_ - x0_ - 1), r.h))
    else:                                         # muchos saltos: tramos seguidos (casillas de menos de 4 px)
        xh = r.x + int(min(h, n) * cw)
        if xh > r.x:
            pygame.draw.rect(L, VERDE_, (r.x, r.y, xh - r.x, r.h))
        if h < n:
            xa = r.x + int((h + 1) * cw)
            pygame.draw.rect(L, ROJO_, (xa, r.y, r.right - xa, r.h))
            pygame.draw.rect(L, AMAR_, (xh, r.y, max(3, xa - xh), r.h))
    pygame.draw.rect(L, DIM, r, 1)

def a11_ruta_txt(ru):
    n, h = ru.get("n") or 0, ru.get("h") or 0
    if h >= n:
        return f"{n} de {n} hechos · ruta terminada"
    return f"{h} de {n} hechos · faltan {n - h}"

# --- cabecera (la de la v2.10 con el botón VIAJE / EN VUELO en lugar de la versión) ----------------------------
def a10_arriba(L, x0, x1, y, st, now):
    est, col, activo = as_estado(now)
    if activo and st.get("pausa"):
        est, col = "EN PAUSA", A10_NAR
    elif activo and st.get("pausa_p"):
        est, col = "PAUSA PEDIDA", A10_NAR
    hb = F["btn"].get_height()
    bcol = col if not activo or int(now * 2) % 2 else WHITE
    x = x0 + put(L, F["btn"], est, (x0, y), bcol) + 24
    n, tot = st.get("salto") or 0, st.get("total") or 0
    xd = 760
    xboton = 560 if a11_on() else xd - 16
    put(L, F["btn"], f"SALTO {n} / {tot}" if tot else "SALTO —", (x, y), WHITE if activo else ORANGE, xboton - 12 - x)
    dest, cls = st.get("dest"), st.get("clase") or ""
    y2 = y + hb + 2
    xx = x0 + put(L, F["small"], ("hacia " + dest.upper()) if dest else "sin ruta", (x0, y2), WHITE if dest else DIM,
                  xd - x0 - 250) + 14
    if cls:
        neu = cls[:1] == "N" and st.get("neu")
        pel, rep = cls.startswith(AS_PELIG), cls[:1] in AS_REPOST
        put(L, F["small"], f"estrella {cls} · " + ("NEUTRONES" if neu else "PELIGROSA" if pel else
            "REPOSTABLE" if rep else "no repostable"), (xx, y2), BLUE if neu else RED if pel else GREEN if rep else DIM,
            xd - xx - 16)
    if a11_on():
        viaje = a11_tab() == "viaje"
        rb = pygame.Rect(xboton, y - 2, xd - 16 - xboton, hb + 2)
        lit = flash.get((230, "a11tab"), 0) > now
        pygame.draw.rect(L, WHITE if lit else ORANGE if viaje else BLACK, rb, border_radius=8)
        pygame.draw.rect(L, ORANGE, rb, 2, border_radius=8)
        put(L, F["small"], "‹ EN VUELO" if viaje else "VIAJE ›", rb.center, BLACK if viaje or lit else ORANGE,
            rb.w - 12, "center")
        lz_hit(rb, "as11", "tab")
    elif AS["st"] is not None:
        put(L, F["tiny"], f"{st.get('v', '')} · hace {max(0, int(now - AS['t']))} s", (xd - 16, y + 4), DIM,
            anchor="topright")
    # combustible y temperatura (igual que la v2.10)
    fuel, cap = st.get("fuel"), st.get("cap")
    put(L, F["tiny"], "COMBUSTIBLE", (xd, y), DIM)
    if fuel is not None and cap:
        pct = max(0.0, min(1.0, fuel / cap))
        c_ = RED if pct < 0.25 else ORANGE if pct < 0.5 else GREEN
        put(L, F["small"], f"{fuel:.1f} t · {pct * 100:.0f} %", (1080, y - 2), c_, anchor="topright")
        bar = pygame.Rect(xd, y + 24, 1080 - xd, 14)
        pygame.draw.rect(L, DIM, bar, 2)
        pygame.draw.rect(L, c_, (bar.x + 3, bar.y + 3, int((bar.w - 6) * pct), bar.h - 6))
    else:
        put(L, F["small"], "—", (1080, y - 2), DIM, anchor="topright")
    tmp = st.get("temp")
    put(L, F["tiny"], "TEMPERATURA", (x1, y), DIM, anchor="topright")
    tc = RED if (tmp or 0) >= 115 or st.get("calor") else ORANGE if (tmp or 0) >= 95 else WHITE
    put(L, F["btn"], (f"{tmp} %" if tmp is not None else "—") + (" ¡CALOR!" if st.get("calor") else ""),
        (x1, y + 20), tc, 170, anchor="topright")

_a10_registro_v210 = a10_registro

def a10_registro(L, r):
    _a10_registro_v210(L, r)
    if a11_on() and AS["st"] is not None:         # la versión del autosalto pasa a la cabecera del REGISTRO
        txt = f"{(AS['st'] or {}).get('v', '')} · hace {max(0, int(time.time() - AS['t']))} s"
        w = tw_(F["tiny"], txt) + 16
        pygame.draw.rect(L, BLACK, (r.right - 12 - w, r.y - 9, w, 18))
        put(L, F["tiny"], txt, (r.right - 20, r.y - 9), DIM, anchor="topright")

# --- cuadro RUTA de EN VUELO: la barra de saltos en lugar del punto N de M de Spansh ---------------------------
_a10_ruta_v210 = a10_ruta

def a10_ruta(L, r, d, st, now):
    ru = ((d or {}).get("asviaje") or {}).get("ruta") if a11_on() and a10_on("asspansh") else None
    if not ru:
        return _a10_ruta_v210(L, r, d, st, now)
    st2 = dict(st, sp={"n": 1, "h": 0, "sig": None})   # reserva el hueco de la derecha (lo tapo abajo)
    _a10_ruta_v210(L, r, d, st2, now)
    xs_ = int(r.x + r.w * 0.52) + 40
    pygame.draw.rect(L, BLACK, (xs_ - 4, r.y + 8, r.right - 10 - xs_, r.h - 14))
    y = r.y + 14
    hs = F["small"].get_height()
    xx = xs_ + put(L, F["small"], "SALTOS", (xs_, y), ORANGE) + 12
    put(L, F["small"], a11_ruta_txt(ru), (xx, y), WHITE, r.right - 20 - xx - 90)
    put(L, F["tiny"], ru.get("src") or "", (r.right - 20, y + 4), DIM, anchor="topright")
    a11_barra(L, (xs_, y + hs + 8, r.right - 20 - xs_, hs - 6), ru)

# --- pestaña VIAJE -------------------------------------------------------------------------------------------
def a11_cartel(L, r, av, modo):
    r = pygame.Rect(r)
    res = ((av or {}).get(modo) or {}).get("res")
    fin = (av or {}).get("fin")
    if av is None:
        txt, col = A11_SIN, (66, 66, 66)
    elif not res:
        txt, col = "SIN VIAJE TODAVÍA", (66, 66, 66)
    elif modo == "toda":
        rid = av.get("rid") or "?"
        txt = (f"RUTA {rid} · {res['n']} saltos · {res['al']:.0f} al · último salto {res['ult'][0]} a "
               f"{res['ult'][1]}")
        col = (21, 101, 192)
    elif fin:
        txt = (f"VIAJE TERMINADO en {fin.get('dest') or '?'} a las {fin.get('hora') or '?'} · {res['n']} saltos, "
               f"{res['al']:.0f} al en {a10_mmss(fin.get('seg') or res['seg'])}")
        col = (106, 27, 154)
    else:
        txt, col = f"VIAJE EN CURSO · último salto {res['ult'][0]} a {res['ult'][1]}", (46, 125, 50)
    pygame.draw.rect(L, col, r, border_radius=6)
    put(L, F["small"], txt, (r.x + 14, r.centery), WHITE, r.w - 28, anchor="midleft")

def a11_ruta_grande(L, r, av):
    ru = (av or {}).get("ruta")
    a10_caja(L, r, "SALTOS DE LA RUTA" + (f" ({ru.get('src')})" if ru else ""), a11_ruta_txt(ru) if ru else None)
    hs = F["small"].get_height()
    if not ru:
        put(L, F["small"], A11_SIN if av is None else "sin ruta trazada (ni de Spansh ni en el juego)",
            (r.x + 16, r.y + (r.h - hs) // 2), DIM, r.w - 32)
        return
    a11_barra(L, (r.x + 16, r.y + 16, r.w - 32, max(24, r.h - hs - 40)), ru)
    y = r.bottom - hs - 8
    if (ru.get("h") or 0) >= (ru.get("n") or 0):
        txt = f"ruta terminada en {ru.get('dest') or '?'}"
    else:
        txt = (f"ahora: {ru.get('ahora') or '?'} -> {ru.get('sig') or '?'}   (destino {ru.get('dest') or '?'})"
               + ("   · desvío fuera de la lista" if ru.get("desvio") else ""))
    put(L, F["small"], txt, (r.x + 16, y), WHITE, r.w - 32)

def a11_resumen(L, r, av, modo, now):
    a10_caja(L, r, "RESUMEN", "se actualiza en cada salto")
    hb = (r.h - 30) // 2
    bw = 250
    for i, (k, txt) in enumerate((("viaje", "ESTE VIAJE"), ("toda", "TODA LA RUTA"))):
        rb = pygame.Rect(r.x + 14, r.y + 16 + i * (hb + 6), bw, hb)
        on = modo == k
        lit = flash.get((230, "a11" + k), 0) > now
        pygame.draw.rect(L, WHITE if lit else ORANGE if on else BLACK, rb, border_radius=8)
        pygame.draw.rect(L, ORANGE, rb, 2, border_radius=8)
        put(L, F["small"], txt, rb.center, BLACK if on or lit else ORANGE, rb.w - 10, "center")
        lz_hit(rb, "as11", k)
    res = ((av or {}).get(modo) or {}).get("res")
    x0 = r.x + bw + 34
    if not res:
        put(L, F["small"], "aún no hay saltos (se rellena solo al activar el autosalto)" if av else A11_SIN,
            (x0, r.centery), DIM, r.right - 16 - x0, anchor="midleft")
        return
    n, al, seg = res["n"], res["al"] or 0.0, res["seg"] or 0
    fil1 = ((str(n), "saltos"), (f"{al:.0f}", "al"), (a10_mmss(seg), ""),
            (a11_n(al / (seg / 3600.0), 0) if seg else "—", "al/h"), (a11_n(al / n if n else None), "al/salto"),
            (a11_n(res.get("tps"), 2), "t/salto"))
    ini = (res.get("inicio") or "")[5:].replace("-", "/")
    ini = (ini[3:5] + "/" + ini[:2] + ini[5:]) if len(ini) >= 5 else ini
    fil2 = ((str(res.get("rep") or 0), "repost."), (str(res.get("sob") or 0), "sobrecargas"),
            (str(res.get("fal") or 0), "fallos"), (str(res.get("repd") or 0), "reparados"),
            (str(res.get("ses") or 1), "sesiones" if modo == "toda" else "sesión"), (ini or "—", "desde"))
    cw = (r.right - 16 - x0) / 6.0
    hs, ht = F["small"].get_height(), F["tiny"].get_height()
    for j, fila in enumerate((fil1, fil2)):
        y = r.y + 16 + j * (hb + 6) + (hb - hs) // 2
        for i, (val, lab) in enumerate(fila):
            cx = int(x0 + i * cw)
            if lab == "desde":
                put(L, F["tiny"], "desde " + val, (cx, y + hs - ht - 1), DIM, int(cw * 1.4))
                continue
            c_ = WHITE if j == 0 else (YELLOW if lab == "repost." else BLUE if lab == "sobrecargas" else
                                         A10_NAR if lab == "fallos" else GREEN if lab == "reparados" else WHITE)
            if j == 1 and val == "0":
                c_ = DIM
            xx = cx + put(L, F["small"], val, (cx, y), c_, int(cw) - 30) + 5
            if lab:
                put(L, F["tiny"], lab, (xx, y + hs - ht - 1), DIM, int(cw) - (xx - cx))

def a11_lista(L, r, av, modo, st):
    a10_caja(L, r, "SALTO A SALTO", "el más nuevo arriba")
    filas = list(reversed(((av or {}).get(modo) or {}).get("filas") or []))
    hs = F["small"].get_height() + 4
    ht = F["tiny"].get_height()
    x0 = r.x + 16
    xr = r.right - 16
    xm = xr - 150            # marcas
    xc = xm - 30             # combustible (derecha)
    xt = xc - 90             # tiempo (derecha)
    xa = xt - 95             # al (derecha)
    xe = xa - 140            # estrella
    xsis = x0 + (170 if modo == "toda" else 110)
    y = r.y + 12
    for txt, x, anc in (("HORA", x0, "topleft"), ("SISTEMA", xsis, "topleft"), ("EST.", xe, "topleft"),
                        ("AL", xa, "topright"), ("TIEMPO", xt, "topright"), ("COMB.", xc, "topright"),
                        ("MARCAS", xm, "topleft")):
        put(L, F["tiny"], txt, (x, y), DIM, anchor=anc)
    y += ht + 4
    if not filas:
        put(L, F["small"], "aún no hay saltos" if av else A11_SIN, (x0, y), DIM, r.w - 32)
        return
    neu = st.get("neu")
    nmax = max(1, (r.bottom - ht - 10 - y) // hs)             # sin pisar la leyenda de abajo
    for i, f in enumerate(filas[:nmax]):
        vj, hora, sis, est, al, seg, comb, rp, so, fa = (list(f) + [None] * 10)[:10]
        yy = y + i * hs
        c_ = WHITE if i == 0 else (190, 190, 190)
        hora_t = (hora or "")[:5]
        if modo == "toda" and vj and len(vj) >= 10:
            hora_t = vj[8:10] + "/" + vj[5:7] + " " + hora_t
        put(L, F["small"], hora_t, (x0, yy), DIM)
        put(L, F["small"], sis or "?", (xsis, yy), c_, xe - xsis - 12)
        k = _as28_kind(est) if est else "?"
        ec = BLUE if neu and (est or "")[:1] == "N" else {"ok": YELLOW, "pel": RED, "p4": PURPLE}.get(k, DIM)
        put(L, F["small"], est or "—", (xe, yy), ec, xa - xe - 70)
        put(L, F["small"], a11_n(al), (xa, yy), c_, anchor="topright")
        put(L, F["small"], a10_mmss(seg), (xt, yy), c_, anchor="topright")
        cc = DIM if comb is None else RED if comb < 25 else ORANGE if comb < 50 else c_
        put(L, F["small"], "—" if comb is None else f"{comb} %", (xc, yy), cc, anchor="topright")
        xx = xm
        for on, lab, col in ((rp, "R", YELLOW), (so, "S", BLUE), (fa, "F", A10_NAR)):
            rr = pygame.Rect(xx, yy + 3, 40, hs - 8)
            if on:
                pygame.draw.rect(L, col, rr, border_radius=4)
                put(L, F["tiny"], lab, rr.center, BLACK, anchor="center")
            xx += 46
    put(L, F["tiny"], "R repostó · S sobrecarga · F fallo", (xr, r.bottom - ht - 4), DIM, anchor="topright")

def lv_autosalto_viaje(L, area, d, flags, now):
    st = AS["st"] or {}
    av = (d or {}).get("asviaje")
    modo = a11_modo()
    x0, x1 = area.x + 10, area.right - 10
    y = area.y + 4
    a10_arriba(L, x0, x1, y, st, now)
    y += F["btn"].get_height() + F["small"].get_height() + 16
    hc = F["small"].get_height() + 16
    a11_cartel(L, (x0, y, x1 - x0, hc), av, modo)
    y += hc + 22
    hs = F["small"].get_height()
    hr = hs * 2 + 50
    a11_ruta_grande(L, pygame.Rect(x0, y, x1 - x0, hr), av)
    y += hr + 22
    hres = 2 * (hs + 16) + 36
    a11_resumen(L, pygame.Rect(x0, y, x1 - x0, hres), av, modo, now)
    y += hres + 22
    # botones del autosalto abajo a la derecha (como en EN VUELO) y la lista a su izquierda
    hb = F["btn"].get_height() + 18
    bw = 270
    activo = as_estado(now)[2]
    sure = now < AS["sure"]
    bx = x1 - bw
    yb = area.bottom - 3 * hb - 16
    a10_boton(L, (bx, yb, bw, hb), "¿SEGURO? TOCA" if sure else "INICIAR", DIM if activo else GREEN, sure,
              "iniciar", ("as10", "iniciar"))
    pz = st.get("pausa") or st.get("pausa_p")
    a10_boton(L, (bx, yb + hb + 8, bw, hb), "SEGUIR" if pz else "PAUSA", GREEN if pz else A10_NAR if "pausa" in st
              else DIM, activo and "pausa" in st, "pausa", ("as10", "pausa"))
    a10_boton(L, (bx, yb + 2 * (hb + 8), bw, hb), "PARAR", RED, activo, "parar", ("as10", "parar"))
    a11_lista(L, pygame.Rect(x0, y, bx - 12 - x0, area.bottom - y - 4), av, modo, st)

_lz_as_v210b = LZ_PANEL.get(230)

def _lz_as_v211(L, area, d, flags, now):
    if a10_on("asnueva") and a11_tab() == "viaje":
        return lv_autosalto_viaje(L, area, d, flags, now)
    return _lz_as_v210b(L, area, d, flags, now)

LZ_PANEL[230] = _lz_as_v211

CHANGES.append(("2.11", "AUTOSALTO: VIAJES Y RUTAS como la pestaña VIAJE del lanzador: barra de SALTOS DE LA RUTA (verde hechos, amarillo ahora, rojo faltan), pestaña VIAJE con VIAJE EN CURSO / TERMINADO, RESUMEN de ESTE VIAJE o TODA LA RUTA y SALTO A SALTO; se actualiza cada 3 s si cambia, como el lanzador, aunque el autosalto esté parado; sender v1.0b26; ALERTAS > AUTOSALTO: VIAJES Y RUTAS"))
PANEL_VER = "v2.11 · 14/12/2026 16:30"
