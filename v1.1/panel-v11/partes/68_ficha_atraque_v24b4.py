# Panel Elite v2.4 · parte 68: v2.4b4 — FICHA DE LA ESTACIÓN AL PEDIR ATRAQUE (como la del juego)
#   Al pedir atraque el journal no trae servicios ni facción: el sender v1.0b22 los rellena con tu última visita
#   o con EDSM. En ESTACIÓN / ATRAQUE salen, debajo de la plataforma y la facción:
#   - ECONOMÍA · GOBIERNO · ALIANZA (p. ej. «Agricultura · Cooperativa · Independiente»).
#   - SERVICIOS PRINCIPALES como en el juego: PLAT. L, EQUIPAMIENTO, ASTILLERO, COMBUSTIBLE, REPARAR, REARMAR,
#     FACTORES INT., TECNOLOGÍA, MATERIALES y MERCADO NEGRO; los que tiene en naranja, los que no en gris tachados.
#     Después, el resto de servicios que tenga.
#   - De dónde sale el dato: «DE TU ÚLTIMA VISITA» o «DE EDSM» (al atracar ya es el del juego).
#   Sin CPU extra: solo cambia qué se dibuja en la misma pantalla.

ALLE_ES = {"Independent": "Independiente", "Federation": "Federación", "Empire": "Imperio", "Alliance": "Alianza",
           "Thargoid": "Thargoide", "Guardian": "Guardianes", "PilotsFederation": "Federación de Pilotos"}
ST_LPAD = {"Coriolis": True, "Orbis": True, "Ocellus": True, "Bernal": True, "Dodec": True, "AsteroidBase": True,
           "CraterPort": True, "FleetCarrier": True, "Outpost": False}
ST_MAIN = [("outfitting", "EQUIPAMIENTO"), ("shipyard", "ASTILLERO"), ("refuel", "COMBUSTIBLE"), ("repair", "REPARAR"),
           ("rearm", "REARMAR"), ("facilitator", "FACTORES INT."), ("techBroker", "TECNOLOGÍA"),
           ("materialtrader", "MATERIALES"), ("blackmarket", "MERCADO NEGRO")]

def st_eco_gov(st):
    bits = [st.get("economy"), st.get("gov"), ALLE_ES.get(st.get("alle"), st.get("alle"))]
    return "  ·  ".join(b for b in bits if b)

def _chips2(L, items, x0, x1, y, font, ylim):
    """Chips en filas; los apagados en gris y tachados. Devuelve la y de debajo."""
    h = font.get_height() + 8
    x = x0
    for t, on in items:
        w_ = tw_(font, t) + 12
        if x + w_ > x1 and x > x0:
            x = x0; y += h + 6
        if y + h > ylim:
            return y
        col = ORANGE if on else DIM
        r = pygame.Rect(x, y, min(w_, x1 - x), h)
        pygame.draw.rect(L, col, r, 2, border_radius=6)
        put(L, font, t, (x + 6, y + 4), col, x1 - x - 12)
        if not on:
            pygame.draw.line(L, DIM, (r.x + 4, r.centery), (r.right - 4, r.centery), 2)
        x += w_ + 6
    return y + h + 8

def st_servicios(L, st, x0, x1, y, ylim, font):
    srv = set(st.get("services") or [])
    if not srv:
        return y
    items = []
    lp = ST_LPAD.get(st.get("type"))
    if lp is not None:
        items.append(("PLAT. L", lp))
    items += [(t, k in srv) for k, t in ST_MAIN]
    main = {k for k, _ in ST_MAIN}
    items += [(t, True) for k, t in SERVICES if k in srv and k not in main]
    src = st.get("src")
    if src and st.get("status") != "ATRACADO" and y + F["tiny"].get_height() <= ylim:
        put(L, F["tiny"], "DE TU ÚLTIMA VISITA" if src == "dock" else "DE EDSM (puede no estar al día)", (x0, y), DIM)
        y += F["tiny"].get_height() + 4
    return _chips2(L, items, x0, x1, y, font, ylim)

def lz_estacion_atraque(L, area, d, flags, now, st):
    d = d or {}
    hs, hb, hg = lz_alturas()
    grande = area.h > 400
    pad, stype = st.get("pad"), st.get("type")
    rot = lz_fondo_estacion(L, area, d, st)
    alt = False
    try:
        alt = dock_alt_on(d)
    except Exception:
        pass
    colw = int(area.w * 0.46)
    col = pygame.Rect(area.x + 6, area.y + 4, colw, area.h - 8)
    x0 = col.right + 18 if (pad or alt) else area.x + 14
    x1 = area.right - 14
    if alt:                                                   # puerto planetario: ALTÍMETRO en la columna
        pygame.draw.rect(L, BLACK, col, border_radius=8)
        pygame.draw.rect(L, DIM, col, 2, border_radius=8)
        draw_alt(L, col.inflate(-8, -8), d, now)
        gs, vs = SPD.get("gs"), alt_vs()
        if gs is not None or vs is not None:
            tot = math.hypot(gs or 0, vs or 0)
            put(L, F["tiny"], "VEL.", (col.right - 50, col.y + 8), DIM, anchor="midtop")
            put(L, F["btn"], f"{tot:.0f}", (col.right - 50, col.y + 8 + F["tiny"].get_height()), WHITE, anchor="midtop")
        try:
            k, lab, c_ = carrier_kind(d, st)
            if k and lab:
                rot = (lab, c_)
        except Exception:
            pass
    elif pad and stype in STARPORTS:
        rad = min(col.w, col.h) // 2 - (28 if grande else 18)
        lz_plataforma(L, col.centerx, col.centery, rad, pad, now)
    elif pad:
        put(L, F["small"], "PLATAFORMA", (col.centerx, col.centery - F["num"].get_height() // 2 - 6), DIM, anchor="midbottom")
        put(L, F["num"], str(pad), col.center, ORANGE, anchor="center")
    y = area.y + 4
    y = lz_nombre_estacion(L, (st.get("name") or "?").upper(), x0, y, x1 - x0)
    if not st_label_shown(d, st):
        put(L, F["small"], ST_TYPE.get(stype, stype or ""), (x0, y), DIM, x1 - x0); y += hs + 4
    status = st.get("status")
    put(L, F["big"] if grande else F["btn"], status, (x0, y), STATUS_COL.get(status, DIM))
    y += (hg if grande else hb) + 4
    if status == "DENEGADO" and st.get("reason"):
        put(L, F["small"], st["reason"], (x0, y), RED, x1 - x0); y += hs + 4
    if pad:
        put(L, F["big"], f"PLATAFORMA {pad}", (x0, y), WHITE, x1 - x0); y += hg + 2
        if stype in STARPORTS:
            h_, d_ = pad_pos(pad)
            put(L, F["btn"], f"a las {h_}  ·  {PAD_DEPTH[d_]}", (x0, y), ORANGE, x1 - x0); y += hb + 6
    if st.get("faction"):
        y = lz_faccion_estacion(L, st["faction"], x0, y, x1 - x0, F["small"])
    ega = st_eco_gov(st)
    if ega:
        put(L, F["small"], ega, (x0, y), WHITE, x1 - x0); y += hs + 4
    left = dock_left(d, now)
    ylim = area.bottom - 4
    if rot:                                                   # rótulo del tipo abajo a la derecha (como antes)
        ylim -= hg + 8
    if left is not None:                                      # reloj de 10 minutos para atracar
        ch = int(min(220, area.h * 0.30))
        cr_ = pygame.Rect(x0, ylim - ch, x1 - x0, ch)
        pygame.draw.rect(L, BLACK, cr_.inflate(8, 8), border_radius=10)
        put(L, F["tiny"], "TIEMPO PARA ATRACAR", (cr_.centerx, cr_.y - 4), DIM, anchor="midbottom")
        draw_flip(L, cr_.inflate(-8, -8), mmss(left), clock_col(left, now), now, "dock")
        ylim = cr_.y - F["tiny"].get_height() - 10
    if st.get("dist") and y + hs <= ylim:
        put(L, F["small"], f"{st['dist']:,.0f} ls de la estrella".replace(",", "."), (x0, y), DIM); y += hs + 6
    if y + hs + 8 <= ylim:
        y = st_servicios(L, st, x0, x1, y, ylim, F["small"] if grande else F["tiny"])
    if rot:
        lab, c_ = rot
        pygame.draw.rect(L, BLACK, (x0 - 6, area.bottom - hg - 10, x1 - x0 + 12, hg + 8))
        put(L, F["big"], lab, (x1, area.bottom - hg - 6), c_, x1 - x0, anchor="topright")

CHANGES.append(("2.4b4", "ATRAQUE: ficha de la estación al pedir atraque (economía, gobierno, alianza y servicios sí/no como en el juego), de tu última visita o de EDSM; necesita el sender v1.0b22"))
PANEL_VER = "v2.4b4 · 04/12/2026 17:45"
