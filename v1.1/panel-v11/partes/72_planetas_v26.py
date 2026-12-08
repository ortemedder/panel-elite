# Panel Elite v2.6 · parte 72: PLANETAS CON BIO Y MINERÍA (necesita el sender v1.0b24, paquete «sysbio»)
#   - 73 EXOBIOLOGÍA: lista PLANETAS CON BIO del sistema (x5, BIO n, géneros analizados, gravedad, distancia, valor).
#   - 74 YACIMIENTOS: lista MINERÍA PLANETARIA (MIN n, GEO n, volcanismo, mejor material, gravedad, distancia).
#   - FICHA DEL PLANETA al tocar una línea: gravedad, temperatura, atmósfera, volcanismo, 3 materiales, todas las
#     señales con su color, géneros con su valor y lo ya analizado.
#   - Automático (CAMBIO AUTO > «PLANETAS: LISTA O FICHA SEGÚN DÓNDE ESTÉS»): en el sistema, las listas; al acercarte
#     a un planeta, su ficha; en superficie, el muestreo de siempre con x5 · gravedad · temperatura · atmósfera arriba
#     (y en YACIMIENTOS la ficha del planeta). Al salir, vuelve a las listas. Lo que toques manda 60 s.
#   - 72 SISTEMA: etiquetas B / M / G junto a cada planeta y, en la ficha del cuerpo marcado, sus señales; tocarla
#     abre la ficha del planeta en EXOBIOLOGÍA.
#   - 2 CUADROS: en ESPECIE ACTUAL y en SRV / RHINO, arriba a la derecha, los datos del planeta.
#   Solo dibuja con lo que manda el sender: no gasta CPU de más.

AUTO_LIST.append(("plaauto", "PLANETAS: LISTA O FICHA SEGÚN DÓNDE ESTÉS"))

PL = {"man": {}, "mt": {}, "pg": {}}
PL_IDLE = 60                                      # segundos que manda lo que has tocado
PL_COL = {"bio": GREEN, "min": ORANGE, "geo": BLUE, "hum": WHITE, "tg": TGCOL, "gd": CYAN, "otr": GREY}
PL_TXT = {"bio": "BIO", "min": "MIN", "geo": "GEO", "hum": "HUM", "tg": "THARG", "gd": "GUARD", "otr": "OTRAS"}
PL_LARGO = {"bio": "BIOLÓGICAS", "min": "MINERÍA PLANETARIA", "geo": "GEOLÓGICAS", "hum": "HUMANAS",
            "tg": "THARGOIDES", "gd": "GUARDIANES", "otr": "OTRAS"}
PL_GRADO = {4: GREEN, 3: CYAN, 2: WHITE, 1: DIM, 0: DIM}

def pl_lista(d):
    sb = (d or {}).get("sysbio") or {}
    sysname = ((d or {}).get("explo") or {}).get("system") or (d or {}).get("system")
    if sysname and sb.get("system") and sb["system"] != sysname:
        return []
    return sb.get("list") or []

def pl_buscar(d, name):
    return next((p for p in pl_lista(d) if p.get("n") == name), None) if name else None

def pl_corto(d, name):
    sysname = ((d or {}).get("sysbio") or {}).get("system") or ""
    return (name[len(sysname):].strip() if sysname and name.startswith(sysname) else name) or name

def pl_sit(d):
    """('sup' | 'cerca' | 'fuera', planeta de la lista donde estás o None)."""
    d = d or {}
    flags, f2 = d.get("Flags", 0), d.get("Flags2", 0)
    p = pl_buscar(d, d.get("body"))
    if not p:
        return "fuera", None
    if flags & 2 or flags & (1 << 26) or f2 & 1:
        return "sup", p
    return "cerca", p

def pl_gn(p):
    return f"{p['g']:.2f} g".replace(".", ",") if p.get("g") is not None else ""

def pl_tc(p):
    return f"{p['t'] - 273.15:.0f} °C" if p.get("t") is not None else ""

def pl_gcol(p):
    g = p.get("g")
    return RED if g is not None and g > 2.5 else ORANGE if g is not None and g > 1.5 else WHITE

def pl_bio_hechos(p):
    gens = p.get("gen") or []
    done = set(p.get("done") or [])
    return sum(1 for g in gens if g[0] in done), len(gens)

def pl_tocar(v, modo):
    PL["man"][v] = modo
    PL["mt"][v] = time.time()

def pl_modo(v, d, now):
    """Qué enseña la vista v: ('lista',), ('ficha', planeta), ('orig',)."""
    man = PL["man"].get(v)
    if man is not None and now - PL["mt"].get(v, 0) < PL_IDLE:
        if man[0] != "ficha" or pl_buscar(d, man[1]):
            return man
    PL["man"][v] = None
    b = (d or {}).get("bio") or {}
    muestreo = b.get("species") and 0 < (b.get("step") or 0) < 3
    if not auto_on("plaauto"):
        if v == 73 and muestreo:
            return ("orig",)
        if v == 74 and ((d or {}).get("rings") or {}).get("planet"):
            return ("orig",)
        return ("lista",)
    sit, p = pl_sit(d)
    if v == 73:
        if muestreo or sit == "sup":
            return ("orig",)
        if sit == "cerca":
            return ("ficha", p["n"])
        return ("lista",)
    R = (d or {}).get("rings") or {}
    if sit == "sup":
        return ("ficha", p["n"])
    if sit == "cerca":
        if R.get("rings") and not p.get("land"):
            return ("orig",)
        return ("ficha", p["n"])
    if R.get("planet") and R.get("rings"):
        return ("orig",)
    return ("lista",)

# ---------------------------------------------------------------------------------------------------------------
# toques
# ---------------------------------------------------------------------------------------------------------------
def _pl_acc_fila(acc, X, Y):
    tap_flash(("pl", acc[1], acc[2]))
    pl_tocar(acc[1], ("ficha", acc[2]))

def _pl_acc_modo(acc, X, Y):
    tap_flash(("pl", acc[1], acc[2]))
    if acc[2] == "auto":
        PL["man"][acc[1]] = None
    else:
        pl_tocar(acc[1], (acc[2],))

def _pl_acc_orden(acc, X, Y):
    tap_flash(("pl", acc[1], "orden"))
    cfg["plorden"] = "v" if cfg.get("plorden", "d") == "d" else "d"
    save_cfg()
    PL["pg"][acc[1]] = 0

def _pl_acc_pag(acc, X, Y):
    tap_flash(("pl", acc[1], "pag"))
    PL["pg"][acc[1]] = PL["pg"].get(acc[1], 0) + 1
    if PL["man"].get(acc[1]):
        PL["mt"][acc[1]] = time.time()

def _pl_acc_sis(acc, X, Y):
    tap_flash(("pl", 72, "ficha"))
    pl_tocar(73, ("ficha", acc[1]))
    ui["view"] = 73

LZ_ACC.update(plfila=_pl_acc_fila, plmodo=_pl_acc_modo, plorden=_pl_acc_orden, plpag=_pl_acc_pag, plsis=_pl_acc_sis)

def pl_boton(L, r, txt, v, clave, accion, col=None, on=False):
    r = pygame.Rect(r)
    lit = flash.get(("pl", v, clave), 0) > time.time()
    col = col or ORANGE
    pygame.draw.rect(L, WHITE if lit else col if on else BLACK, r, border_radius=6)
    pygame.draw.rect(L, WHITE if lit else col, r, 2, border_radius=6)
    put(L, F["small"], txt, r.center, BLACK if (lit or on) else col, r.w - 10, anchor="center")
    lz_hit(r, *accion)

def pl_barra(L, area, v, titulo, botones):
    """Barra de arriba: título a la izquierda y botones a la derecha. Devuelve la y donde empieza el resto."""
    hs = F["small"].get_height()
    bh = hs + 14
    x = area.right - 8
    for txt, clave, accion, on in reversed(botones):
        w = tw_(F["small"], txt) + 30
        pl_boton(L, (x - w, area.y + 4, w, bh), txt, v, clave, accion, on=on)
        x -= w + 10
    put(L, F["btn"], titulo, (area.x + 14, area.y + 4 + (bh - F["btn"].get_height()) // 2), ORANGE, x - area.x - 24)
    y = area.y + bh + 12
    pygame.draw.line(L, DIM, (area.x + 14, y - 4), (area.right - 14, y - 4), 2)
    return y

def pl_chips(L, x, y, sg, orden, font, maxx):
    """BIO 4  MIN 23 ... en sus colores. Devuelve la x final."""
    for k in orden:
        if not sg.get(k):
            continue
        t = f"{PL_TXT[k]} {sg[k]}"
        w = tw_(font, t)
        if x + w > maxx:
            break
        put(L, font, t, (x, y), PL_COL[k])
        x += w + 16
    return x

# ---------------------------------------------------------------------------------------------------------------
# LISTAS
# ---------------------------------------------------------------------------------------------------------------
def pl_vista_lista(L, area, d, v, now, con_auto):
    todos = pl_lista(d)
    orden = cfg.get("plorden", "d")
    if v == 73:
        lst = [p for p in todos if (p.get("s") or {}).get("bio")]
        clave = (lambda p: -(p.get("v") or 0)) if orden == "v" else (lambda p: p.get("d") or 0)
        titulo = f"PLANETAS CON BIO · {len(lst)}"
        txt_orden = "ORDEN: VALOR" if orden == "v" else "ORDEN: DISTANCIA"
    else:
        lst = [p for p in todos if (p.get("s") or {}).get("min") or (p.get("s") or {}).get("geo")]
        clave = ((lambda p: -((p.get("s") or {}).get("min", 0) * 100 + (p.get("s") or {}).get("geo", 0)))
                 if orden == "v" else (lambda p: p.get("d") or 0))
        titulo = f"MINERÍA PLANETARIA · {len(lst)}"
        txt_orden = "ORDEN: CANTIDAD" if orden == "v" else "ORDEN: DISTANCIA"
    lst = sorted(lst, key=clave)
    bot = [(txt_orden, "orden", ("plorden", v), False)]
    if con_auto:
        bot.append(("AUTO", "auto", ("plmodo", v, "auto"), False))
    elif v == 73 and ((d or {}).get("bio") or {}).get("species"):
        bot.append(("MUESTREO", "orig", ("plmodo", v, "orig"), False))
    elif v == 74 and ((d or {}).get("rings") or {}).get("planet"):
        bot.append(("ANILLOS", "orig", ("plmodo", v, "orig"), False))
    y = pl_barra(L, area, v, titulo, bot)
    hs, hb = F["small"].get_height(), F["btn"].get_height()
    x0, x1 = area.x + 14, area.right - 14
    pie = area.bottom - 6
    b_ = (d or {}).get("bio") or {}
    if v == 73 and b_.get("unsold") is not None:
        hb_ = F["btn"].get_height()
        pie = area.bottom - hb_ - 14
        pygame.draw.line(L, DIM, (area.x + 14, pie), (area.right - 14, pie), 2)
        put(L, F["btn"], f"MUESTRAS SIN VENDER: {b_.get('unsold', 0)}", (area.x + 14, pie + 6), ORANGE)
        if b_.get("unsold_cr"):
            put(L, F["btn"], f"~ {cr(b_['unsold_cr'])} cr", (area.right - 14, pie + 6), ORANGE, anchor="topright")
        pie -= 6
    if not lst:
        msg = ("Sin datos del sender v1.0b24" if not (d or {}).get("sysbio") else
               "Ningún planeta con señales biológicas" if v == 73 else "Ningún planeta con minería o geología")
        put(L, F["btn"], msg, (area.centerx, (y + pie) // 2 - hs), DIM, area.w - 40, anchor="center")
        put(L, F["small"], "escanea el sistema (FSS) y mapea los planetas con la sonda (DSS)",
            (area.centerx, (y + pie) // 2 + hb), DIM, area.w - 40, anchor="center")
        return
    rh = hb + hs + 16
    per = max(1, (pie - y - (hb + 14)) // rh)
    pages = max(1, (len(lst) + per - 1) // per)
    pg = PL["pg"].get(v, 0) % pages
    PL["pg"][v] = pg
    w = x1 - x0
    for p in lst[pg * per:(pg + 1) * per]:
        r = pygame.Rect(area.x + 8, y, area.w - 16, rh - 6)
        sg = p.get("s") or {}
        hechos, ngen = pl_bio_hechos(p)
        completo = v == 73 and ngen and hechos >= ngen
        pygame.draw.rect(L, (10, 40, 16) if completo else (24, 14, 4), r, border_radius=6)
        pygame.draw.rect(L, GREEN if completo else DIM, r, 1, border_radius=6)
        yy = r.y + 4
        nx = put(L, F["btn"], pl_corto(d, p["n"]), (x0, yy), GREEN if completo else ORANGE, w * 0.30)
        xb = x0 + max(nx + 14, int(w * 0.16))
        if p.get("x5") and v == 73:
            xb += put(L, F["small"], "x5", (xb, yy + (hb - hs) // 2), AMBAR) + 14
        orden_s = ("bio", "min", "geo", "hum", "tg", "gd", "otr") if v == 73 else ("min", "geo", "bio", "hum", "tg", "gd", "otr")
        pl_chips(L, xb, yy + (hb - hs) // 2, sg, orden_s, F["small"], x0 + int(w * 0.62))
        put(L, F["small"], f"{p.get('d', 0):,} ls".replace(",", "."), (x1, yy + (hb - hs) // 2), DIM, anchor="topright")
        y2 = yy + hb + 2
        x = x0
        if v == 73:
            if ngen:
                x += put(L, F["small"], f"{hechos}/{ngen} ANALIZADOS", (x, y2), GREEN if hechos else WHITE) + 20
                x += put(L, F["small"], " · ".join(g[0] for g in p["gen"]), (x, y2), DIM, w * 0.45) + 20
            else:
                x += put(L, F["small"], "géneros: falta la sonda (DSS)", (x, y2), DIM, w * 0.45) + 20
        else:
            mat = max(p.get("mat") or [], key=lambda m: (m[2], m[1]), default=None)
            if mat:
                x += put(L, F["small"], f"{mat[0]} {mat[1]:.1f} %".replace(".", ","), (x, y2), PL_GRADO.get(mat[2], WHITE)) + 24
            if p.get("vol"):
                x += put(L, F["small"], p["vol"], (x, y2), BLUE if p["vol"] != "sin volcanismo" else DIM, w * 0.38) + 20
        gx = x0 + int(w * 0.66)
        if p.get("g") is not None:
            put(L, F["small"], pl_gn(p), (gx, y2), pl_gcol(p))
        if v == 73 and p.get("v"):
            put(L, F["small"], f"~{cr(p['v'])} cr", (x1, y2), GREEN if p.get("x5") else ORANGE, anchor="topright")
        elif p.get("t") is not None:
            put(L, F["small"], pl_tc(p), (x1, y2), DIM, anchor="topright")
        lz_hit(r, "plfila", v, p["n"])
        y += rh
    if pages > 1:
        pl_boton(L, (area.centerx - 120, pie - hb - 8, 240, hb + 8), f"más  v   {pg + 1}/{pages}", v, "pag", ("plpag", v))

# ---------------------------------------------------------------------------------------------------------------
# FICHA DEL PLANETA
# ---------------------------------------------------------------------------------------------------------------
def pl_vista_ficha(L, area, d, v, now, name, con_auto):
    p = pl_buscar(d, name)
    if not p:
        return pl_vista_lista(L, area, d, v, now, con_auto)
    bot = [("LISTA", "lista", ("plmodo", v, "lista"), False)]
    if con_auto:
        bot.append(("AUTO", "auto", ("plmodo", v, "auto"), False))
    R = (d or {}).get("rings") or {}
    if v == 74 and R.get("planet") == name and R.get("rings"):
        bot.insert(0, ("ANILLOS", "orig", ("plmodo", v, "orig"), False))
    elif v == 73 and ((d or {}).get("bio") or {}).get("species") and (d or {}).get("body") == name:
        bot.insert(0, ("MUESTREO", "orig", ("plmodo", v, "orig"), False))
    y = pl_barra(L, area, v, pl_corto(d, name).upper(), bot)
    hs, hb = F["small"].get_height(), F["btn"].get_height()
    x0, x1 = area.x + 14, area.right - 14
    # cabecera: tipo, distancia, x5, 1º, mapeado
    x = x0
    x += put(L, F["small"], p.get("cls") or "", (x, y), ORANGE) + 20
    x += put(L, F["small"], f"{p.get('d', 0):,} ls".replace(",", "."), (x, y), DIM) + 20
    if p.get("x5"):
        x += put(L, F["small"], "x5 PRIMERA PISADA", (x, y), AMBAR) + 20
    if p.get("fd"):
        x += put(L, F["small"], "1º DESCUBRIMIENTO", (x, y), GREEN) + 20
    if p.get("map"):
        x += put(L, F["small"], "MAPEADO", (x, y), BLUE) + 20
    if p.get("land") is False:
        put(L, F["small"], "NO ATERRIZABLE", (x, y), RED)
    y += hs + 12
    xm = area.x + int(area.w * 0.46)
    # izquierda: el planeta
    yl = y
    filas = [("GRAVEDAD", pl_gn(p), pl_gcol(p)), ("TEMPERATURA", pl_tc(p), WHITE),
             ("ATMÓSFERA", p.get("atm") or "?", WHITE), ("VOLCANISMO", p.get("vol") or "?",
                                                         BLUE if p.get("vol") and p["vol"] != "sin volcanismo" else DIM)]
    for lab, val, col in filas:
        if not val:
            continue
        put(L, F["tiny"], lab, (x0, yl), DIM)
        yl += F["tiny"].get_height()
        put(L, F["small"], val, (x0, yl), col, xm - x0 - 20)
        yl += hs + 8
    if p.get("mat"):
        put(L, F["tiny"], "MATERIALES", (x0, yl), DIM)
        yl += F["tiny"].get_height()
        for nm, pct, gr in p["mat"]:
            put(L, F["small"], nm, (x0, yl), PL_GRADO.get(gr, WHITE), (xm - x0) * 0.6)
            put(L, F["small"], f"{pct:.1f} %".replace(".", ","), (xm - 30, yl), PL_GRADO.get(gr, WHITE), anchor="topright")
            yl += hs + 4
    pygame.draw.line(L, DIM, (xm - 10, y), (xm - 10, area.bottom - 10), 2)
    # derecha: señales y géneros
    xr, wr = xm + 8, x1 - xm - 8
    yr = y
    put(L, F["tiny"], "SEÑALES", (xr, yr), DIM)
    yr += F["tiny"].get_height() + 2
    sg = p.get("s") or {}
    orden_s = ("bio", "min", "geo", "hum", "tg", "gd", "otr") if v == 73 else ("min", "geo", "bio", "hum", "tg", "gd", "otr")
    if not sg:
        put(L, F["small"], "sin señales", (xr, yr), DIM); yr += hs + 6
    for k in orden_s:
        if not sg.get(k):
            continue
        put(L, F["small"], PL_LARGO[k], (xr, yr), PL_COL[k], wr - 60)
        put(L, F["small"], str(sg[k]), (x1, yr), PL_COL[k], anchor="topright")
        yr += hs + 4
    if sg.get("bio"):
        yr += 6
        hechos, ngen = pl_bio_hechos(p)
        put(L, F["tiny"], f"GÉNEROS · {hechos}/{ngen or sg['bio']} ANALIZADOS", (xr, yr), DIM)
        yr += F["tiny"].get_height() + 2
        done = set(p.get("done") or [])
        lim = area.bottom - hb - 16
        if not p.get("gen"):
            put(L, F["small"], "falta mapear con la sonda (DSS)", (xr, yr), DIM, wr); yr += hs + 4
        for nm, val, lo, hi in p.get("gen") or []:
            if yr + hs > lim:
                break
            ok = nm in done
            put(L, F["small"], ("OK " if ok else "") + nm, (xr, yr), GREEN if ok else WHITE, wr * 0.55)
            rng = f"~{cr(val)}" + (f" ({cr(lo)}-{cr(hi)})" if hi > lo and wr > 500 else "")
            put(L, F["small"], rng, (x1, yr), DIM if ok else ORANGE, wr * 0.45, anchor="topright")
            yr += hs + 4
        if p.get("v"):
            pend = sum(g[1] for g in p.get("gen") or [] if g[0] not in done)
            txt = f"VALOR ~{cr(p['v'])} cr" + (f" · falta ~{cr(pend)}" if pend and pend < p["v"] else "")
            put(L, F["btn"], txt, (x1, area.bottom - hb - 8), GREEN if p.get("x5") else ORANGE, wr, anchor="topright")

# ---------------------------------------------------------------------------------------------------------------
# franja de arriba en el muestreo: x5 · gravedad · temperatura · atmósfera
# ---------------------------------------------------------------------------------------------------------------
def pl_franja(d, p):
    bits = []
    if p.get("x5"):
        bits.append(("x5", AMBAR))
    if p.get("g") is not None:
        bits.append((pl_gn(p), pl_gcol(p)))
    if p.get("t") is not None:
        bits.append((pl_tc(p), WHITE))
    if p.get("atm"):
        bits.append((p["atm"], DIM))
    return bits

def pl_dibuja_franja(L, area, d, v, p, bot):
    hs = F["small"].get_height()
    bh = hs + 10
    x = area.right - 8
    for txt, clave, accion in reversed(bot):
        w = tw_(F["small"], txt) + 26
        pl_boton(L, (x - w, area.y + 2, w, bh), txt, v, clave, accion)
        x -= w + 8
    xx = area.x + 14
    for t, col in (pl_franja(d, p) if p else []):
        w = tw_(F["small"], t)
        if xx + w > x - 10:
            break
        put(L, F["small"], t, (xx, area.y + 2 + (bh - hs) // 2), col)
        xx += w + 22
    pygame.draw.line(L, DIM, (area.x + 14, area.y + bh + 6), (area.right - 14, area.y + bh + 6), 1)
    return area.y + bh + 10

# ---------------------------------------------------------------------------------------------------------------
# 73 y 74 con todo esto
# ---------------------------------------------------------------------------------------------------------------
_lv_bio_v26, _lv_rings_v26 = lv_bio, lv_rings

def lv_bio(L, area, d, flags, now):
    area = pygame.Rect(area)
    if not (d or {}).get("sysbio"):
        return _lv_bio_v26(L, area, d, flags, now)
    modo = pl_modo(73, d, now)
    con_auto = PL["man"].get(73) is not None and auto_on("plaauto")
    if modo[0] == "ficha":
        return pl_vista_ficha(L, area, d, 73, now, modo[1], con_auto)
    if modo[0] == "lista":
        return pl_vista_lista(L, area, d, 73, now, con_auto)
    p = pl_buscar(d, (d or {}).get("body")) or pl_buscar(d, ((d or {}).get("bio") or {}).get("body"))
    bot = [("LISTA", "lista", ("plmodo", 73, "lista"))]
    if con_auto:
        bot.append(("AUTO", "auto", ("plmodo", 73, "auto")))
    y = pl_dibuja_franja(L, area, d, 73, p, bot)
    return _lv_bio_v26(L, pygame.Rect(area.x, y, area.w, area.bottom - y), d, flags, now)

def lv_rings(L, area, d, flags, now):
    area = pygame.Rect(area)
    if not (d or {}).get("sysbio"):
        return _lv_rings_v26(L, area, d, flags, now)
    modo = pl_modo(74, d, now)
    con_auto = PL["man"].get(74) is not None and auto_on("plaauto")
    if modo[0] == "ficha":
        return pl_vista_ficha(L, area, d, 74, now, modo[1], con_auto)
    if modo[0] == "lista" or not ((d or {}).get("rings") or {}).get("planet"):
        return pl_vista_lista(L, area, d, 74, now, con_auto)
    p = pl_buscar(d, ((d or {}).get("rings") or {}).get("planet"))
    bot = [("LISTA", "lista", ("plmodo", 74, "lista"))]
    if p:
        bot.insert(0, ("PLANETA", "ficha", ("plfila", 74, p["n"])))
    if con_auto:
        bot.append(("AUTO", "auto", ("plmodo", 74, "auto")))
    hs = F["small"].get_height()
    y = area.y + hs + 22
    x = area.right - 8
    for txt, clave, accion in reversed(bot):
        w = tw_(F["small"], txt) + 26
        pl_boton(L, (x - w, area.bottom - hs - 16, w, hs + 10), txt, 74, clave, accion)
        x -= w + 8
    return _lv_rings_v26(L, pygame.Rect(area.x, area.y, area.w, area.h - hs - 20), d, flags, now)

LZ_PANEL.update({73: lv_bio, 74: lv_rings})
for _v, _fn in ((73, lv_bio), (74, lv_rings)):
    LZ_CELDA[_v] = (lambda fn: (lambda L, d, flags, now: fn(L, pygame.Rect(0, 0, CW0, CH0), d, flags, now)))(_fn)

# ---------------------------------------------------------------------------------------------------------------
# 72 SISTEMA: etiquetas junto a los planetas y señales en la ficha del cuerpo marcado
# ---------------------------------------------------------------------------------------------------------------
def pl_etiquetas(L, d, mapa):
    lst = {p["n"]: p for p in pl_lista(d) if p.get("s")}
    if not lst:
        return
    f = F["tiny"]
    nombres = {o.get("id"): o.get("name") for o in (d or {}).get("orbits") or []}
    for i_, x, y in LZ.get("orhits") or []:
        p = lst.get(nombres.get(i_))
        if not p or not mapa.collidepoint(x, y):
            continue
        xx = x + 12
        for k in ("bio", "min", "geo", "tg", "gd"):
            c = p["s"].get(k)
            if not c:
                continue
            t = f"{PL_TXT[k][0]}{c}"
            w = tw_(f, t)
            if xx + w > mapa.right:
                break
            put(L, f, t, (xx, y + 24), PL_COL[k])
            xx += w + 6
        if p.get("x5") and p["s"].get("bio") and xx + tw_(f, "x5") < mapa.right:
            put(L, f, "x5", (xx, y + 24), AMBAR)

_lz_or_cuerpo_v26 = lz_or_cuerpo

def lz_or_cuerpo(L, d, orbits, box, sel=True):
    r_ = _lz_or_cuerpo_v26(L, d, orbits, box, sel)
    if not (r_ and sel):
        return r_
    o = next((x for x in orbits if x.get("id") == orr["sel"]), None)
    p = pl_buscar(d, (o or {}).get("name"))
    if not p:
        return r_
    hs = F["small"].get_height()
    y = box.bottom - 3 * hs - 20
    pygame.draw.line(L, DIM, (box.x + 12, y - 6), (box.right - 12, y - 6), 1)
    x = pl_chips(L, box.x + 12, y, p.get("s") or {}, ("bio", "min", "geo", "hum", "tg", "gd", "otr"), F["small"], box.right - 12)
    if p.get("x5") and (p.get("s") or {}).get("bio"):
        put(L, F["small"], "x5", (x, y), AMBAR)
    lit = flash.get(("pl", 72, "ficha"), 0) > time.time()
    put(L, F["small"], "FICHA DEL PLANETA >", (box.x + 12, y + hs + 6), WHITE if lit else ORANGE, box.w - 24)
    lz_hit(box, "plsis", p["n"])
    return r_

_lz_orbitas_v26 = lz_orbitas

def lz_orbitas(L, mapa, d, flags, now, lateral):
    r_ = _lz_orbitas_v26(L, mapa, d, flags, now, lateral)
    try:
        pl_etiquetas(L, d, pygame.Rect(mapa))
    except Exception as e:
        log_exc("etiquetas de planetas", e)
    return r_

# ---------------------------------------------------------------------------------------------------------------
# 2 CUADROS: datos del planeta arriba a la derecha de ESPECIE ACTUAL y de SRV / RHINO
# ---------------------------------------------------------------------------------------------------------------
PL["c2d"] = None
_c2_marco_v26 = c2_marco

def c2_marco(Z, titulo, dch=None, col=ORANGE, dcol=DIM):
    d = PL.get("c2d")
    if d and (titulo == "ESPECIE ACTUAL" or titulo == (d.get("srvtype") or "SRV").upper()):
        p = pl_buscar(d, d.get("body")) or pl_buscar(d, (d.get("bio") or {}).get("body"))
        if p:
            if titulo == "ESPECIE ACTUAL":
                bits = [t for t, _ in pl_franja(d, p)[:3]]
            else:
                sg = p.get("s") or {}
                bits = [f"{PL_TXT[k]} {sg[k]}" for k in ("min", "geo") if sg.get(k)]
                mat = max(p.get("mat") or [], key=lambda m: (m[2], m[1]), default=None)
                if mat:
                    bits.append(f"{mat[0]} {mat[1]:.1f} %".replace(".", ","))
                if p.get("g") is not None:
                    bits.append(pl_gn(p))
            if bits:
                dch, dcol = "  ·  ".join(bits), AMBAR if p.get("x5") and titulo == "ESPECIE ACTUAL" else WHITE
    return _c2_marco_v26(Z, titulo, dch, col, dcol)

_lz_tablero_v26 = lz_tablero

def lz_tablero(S, d, flags, now):
    PL["c2d"] = d if (d or {}).get("sysbio") else None
    try:
        return _lz_tablero_v26(S, d, flags, now)
    finally:
        PL["c2d"] = None

CHANGES.append(("2.6", "PLANETAS CON BIO (EXOBIOLOGÍA) y MINERÍA PLANETARIA (YACIMIENTOS) del sistema, FICHA DEL PLANETA (gravedad, temperatura, atmósfera, volcanismo, materiales, señales, géneros y valor), cambio solo según dónde estés y etiquetas en SISTEMA; sender v1.0b24"))
SENDER_OK = SENDER_REQ = "v1.0b24"
PANEL_VER = "v2.6 · 06/12/2026 14:00"
