# Panel Elite v2.4 · parte 65: v2.4b1 — CANDADO EN TODAS LAS PANTALLAS DEL MENÚ (petición de los testeadores)
#   - El candado del tablero (v2.2b5) sale ahora también en la barra de arriba de todas las pantallas del MENÚ de la
#     HDMI, junto a «< MENÚ». Mismo dibujo: cerrado late en ámbar con borde ámbar; abierto en gris.
#   - Cerrado: la pantalla del MENÚ que ves no vuelve sola al tablero a los 20 s, no la cambia ningún CAMBIO AUTO
#     (atraque, combate, SRV, FSS, supercrucero, partida cargada...) y se puede seguir navegando por el MENÚ.
#   - Se suelta al tocarlo otra vez, al volver tú al tablero, al reiniciar el panel y al entrar en combate
#     (CAMBIO AUTO > EL COMBATE QUITA LA PANTALLA FIJADA, sí de fábrica): entonces la HDMI pasa al tablero de combate.
#     Si lo fijas en una pantalla de combate (6 COMBATE, 9 CAZA, COMBATE + CAZA), el combate no lo suelta.
#   - La pantalla de espera sigue con su botón FIJAR / SEGUIR. Los avisos y la recogida de combustible, sin candado.
#   - CPU: nada nuevo mientras está abierto; cerrado solo late con el redibujo del MENÚ de siempre.

MFIX = {"on": False, "abre": 0.0, "comb": False, "v": None}
MFIX_R = pygame.Rect(254, 16, 74, 74)                 # en la barra del MENÚ, junto a «< MENÚ»
MFIX_COMB_VIEWS = (6, 9, 191)
# CAMBIO AUTO que cambian la pantalla: con el candado cerrado en el MENÚ no hacen nada
MFIX_AUTO = {"docking", "market", "interdicted", "underattack", "arrsig", "arrst", "prospector", "srv", "fighter",
             "embark", "foot", "fss", "combatmusic", "ppmenu", "sqmenu", "colonia", "supercrucero", "salida",
             "galmap", "sysmap"}

def mfix_activo():
    return MFIX["on"] and lienzo_on() and hdmi_panel()

def mfix_soltar(motivo, tablero=False):
    if MFIX["on"]:
        MFIX.update(on=False, abre=time.time())
        plog(f"MENÚ FIJADO: suelta ({motivo})")
    HDMIF["t"] = time.time()                          # cuenta los 20 s desde ahora
    if tablero and hdmi_panel():
        cfg["hdmi"] = "tablero"; save_cfg()
    TAP_EV.set()

def mfix_tocar():
    tap_flash(("mfix",))
    if MFIX["on"]:
        return mfix_soltar("candado")
    with lock:
        d = state["data"] or {}
    try:
        MFIX["comb"] = str(_big_mode_base(d, d.get("Flags", 0))).startswith("COMBATE")
    except Exception:
        MFIX["comb"] = False
    MFIX.update(on=True, v=ui.get("view"))
    plog(f"MENÚ FIJADO: {MENU.get(ui.get('view'), ui.get('view'))}")
    TAP_EV.set()

LZ_ACC["mfix"] = lambda acc, X, Y: mfix_tocar()

_auto_on_v24b1 = auto_on

def auto_on(k):
    if k in MFIX_AUTO and mfix_activo():
        return False
    return _auto_on_v24b1(k)

_hdmi_vuelta_v24b1 = hdmi_vuelta

def hdmi_vuelta(now):
    if mfix_activo():
        return
    return _hdmi_vuelta_v24b1(now)

def mfix_vigila(now):
    """Cada imagen del MENÚ: se suelta si has vuelto al tablero o si empieza un combate."""
    if not MFIX["on"]:
        return
    if not lienzo_on() or not hdmi_panel():
        return mfix_soltar("tablero")
    with lock:
        d, rx = state["data"], state["rx"]
    if not d or now - rx > 5:
        return
    try:
        comb = str(_big_mode_base(d, d.get("Flags", 0))).startswith("COMBATE")
    except Exception:
        return
    if comb and not MFIX["comb"] and ui.get("view") not in MFIX_COMB_VIEWS \
            and (cfg.get("autoev") or {}).get("fixcomb", True):
        MFIX["comb"] = comb
        return mfix_soltar("combate", tablero=True)
    MFIX["comb"] = comb

_render_v24b1 = render

def render(surf):
    try:
        mfix_vigila(time.time())
    except Exception as e:
        log_exc("menú fijado", e)
    if mfix_activo():
        LGB["t"] = 0                                  # partida cargada: no pasa a 4 CUADROS
    return _render_v24b1(surf)

def lz_panel_barra(L, v, d, flags, now, online):
    rb = pygame.Rect(12, 10, 230, LZ_TOP - 22)
    pygame.draw.rect(L, ORANGE, rb, 3, border_radius=10)
    put(L, F["btn"], "MENÚ" if v == 100 else "< INICIO" if v == 0 else "< MENÚ", rb.center, ORANGE, rb.w - 10, anchor="center")
    lz_hit(rb, "old", BACK.centerx, BACK.centery)
    # candado
    lz_candado(L, MFIX_R, now, MFIX["on"], MFIX["abre"])
    if flash.get(("mfix",), 0) > now:
        pygame.draw.rect(L, WHITE, MFIX_R, 3, border_radius=10)
    lz_hit(MFIX_R.inflate(10, 12), "mfix")
    x0 = MFIX_R.right + 16
    title = ("MENÚ PRINCIPAL" if (d or {}).get("menu") else ((d or {}).get("system") or "---").upper()) if online else "SIN DATOS"
    alerta = next((t for b, t in ALERTS if flags & (1 << b)), None) if online else None
    g = tab_group(v)[0]
    if alerta and g:
        put(L, F["big"], alerta, (x0, 4), RED, 540)
    else:
        put(L, F["big"], title, (x0, 4), (GREEN if (d or {}).get("menu") else ORANGE) if online else DIM, 540)
    # engranaje
    gr = pygame.Rect(LW - 110, 8, 96, LZ_TOP - 18)
    on = v in (12, 121, 122, 1244, 1245)
    col = WHITE if flash.get(("gear",), 0) > now else ORANGE
    if on:
        pygame.draw.rect(L, ORANGE, gr, 3, border_radius=10)
    cx, cy = gr.center
    rot = now * 40
    for a in range(8):
        r_ = math.radians(a * 45 + rot)
        pygame.draw.line(L, col, (cx + 24 * math.cos(r_), cy + 24 * math.sin(r_)), (cx + 37 * math.cos(r_), cy + 37 * math.sin(r_)), 12)
    pygame.draw.circle(L, col, (cx, cy), 28)
    pygame.draw.circle(L, BLACK, (cx, cy), 11)
    lz_hit(gr, "old", GEAR.centerx, GEAR.centery)
    # v2.13b: con CONSUMO, los datos de la Pi van a la izquierda de la rueda (parte 82) y lo demás les hace sitio
    der = PERF_COL_X - 44 if cfg.get("perf") else gr.x - 30      # hasta dónde llega el combustible
    if power["now"] and int(now * 2) % 2 == 0:
        draw_bolt(L, der + 8 if cfg.get("perf") else gr.x - 44, 30, RED, 2.2)
    fuel = ((d or {}).get("Fuel") or {}).get("FuelMain")
    cap = (d or {}).get("fuelcap")
    if online and fuel is not None:
        pct = max(0.0, min(1.0, fuel / cap)) if cap else None
        bx = pygame.Rect(LW - 400, 8, der - (LW - 400), 24)
        pygame.draw.rect(L, DIM, bx, 2, border_radius=4)
        if pct is not None:
            pygame.draw.rect(L, RED if pct < 0.25 else ORANGE, (bx.x + 4, bx.y + 4, int((bx.w - 8) * pct), bx.h - 8))
        put(L, F["tiny"], f"FUEL {fuel:.1f} t", (bx.x, 36), ORANGE)              # v2.13b: por encima de las pestañas
    mode = (d or {}).get("mode") if online else None
    if mode and not g:
        put(L, F["tiny"], f"MODO: {mode}", (LW - 400, 76), RED, der - (LW - 400))
    if g:
        LZ["tab480"] = True                            # v2.13b: el sitio de cada pestaña, con la letra de 480x320 (la que
        try:                                           # usa el toque); con la grande, algunas pestañas no se abrían
            tabs = tab_rects(v)
        finally:
            LZ["tab480"] = False
        ws = [tw_(F["small"], name) + 36 for _, name, _, _ in tabs]
        lim = der if cfg.get("perf") else gr.x - 12                                # con el candado hay menos sitio: se estrechan si no caben
        tot = sum(ws) + 8 * (len(ws) - 1)
        if tot > lim - x0:                               # v2.13b: antes de cortar los nombres, letra pequeña y menos borde
            ws = [tw_(F["tiny"], name) + 8 for _, name, _, _ in tabs]
            tot = sum(ws) + 8 * (len(ws) - 1)
        k = min(1.0, (lim - x0 - 8 * (len(ws) - 1)) / max(1, sum(ws))) if tot > lim - x0 else 1.0
        x = x0
        for (t, name, r_old, act), w0 in zip(tabs, ws):
            w_ = max(40, int(w0 * k))
            r = pygame.Rect(x, 62, w_, 40)
            new = t == 130 and galnet["new"]
            c_ = GREEN if new else ORANGE
            if act:
                pygame.draw.rect(L, c_, r, border_radius=8)
                put_fit(L, ("small", "tiny"), name, r.center, BLACK, r.w - 2, anchor="center")
            else:
                pygame.draw.rect(L, c_ if new else DIM, r, 2, border_radius=8)
                put_fit(L, ("small", "tiny"), name, r.center, c_, r.w - 2, anchor="center")
            lz_hit(r.inflate(4, 10), "old", r_old.centerx, r_old.centery)
            x += w_ + 8
    elif alerta:
        put(L, F["small"], alerta, (x0, 66), RED, 520)
    elif v:
        put(L, F["small"], MENU.get(v, f"MENU {v}") + (" · FIJADA" if MFIX["on"] else ""), (x0, 66),
            AMBAR if MFIX["on"] else DIM, 520)
    pygame.draw.line(L, AMBAR if MFIX["on"] else DIM, (0, LZ_TOP - 4), (LW, LZ_TOP - 4), 2)

_render_big_panel_v24b1 = render_big_panel

def render_big_panel(S):
    now = time.time()
    r = _render_big_panel_v24b1(S)
    if LZ.get("pv") is not None and MFIX["on"]:
        rr = lz_real((1, LZ_TOP - 4, LW - 2, LH - LZ_TOP + 3))
        f_ = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(now * math.pi))
        pygame.draw.rect(S, tuple(int(c * f_) for c in AMBAR), rr, 2)
    return r
