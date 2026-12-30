# Panel v2.10 «AUTOSALTO: más info» (parte 77) · el sender no cambia (v1.0b25); necesita el autosalto v2.0 beta 4
# 3 NAVEGACIÓN > AUTOSALTO dibujado a 1280x800 de verdad (antes era la pantalla de 480x320 con el adaptador):
#   - Arriba: estado, salto N/M, destino y su estrella; combustible y temperatura.
#   - PROCESO 1 NORMAL · 2 REPOSTAR · 3 ESCAPE · 4 ENANA · 5 NEUTRONES (nuevo), FASE con sus segundos (rojo si tarda
#     el doble de lo normal, como la v2.8), SOBRECARGAS del viaje (y cuenta para reparar n/25) y VISION IA.
#   - DELANTE (la mira del autosalto): LIBRE verde, ESTRELLA rojo, DENTRO DEL ARO rosa, RESPLANDOR naranja,
#     SALTANDO azul, con los segundos de estrella / aro de este salto.
#   - ÚLTIMOS 20 SALTOS: barras verde normal, amarillo repostó, naranja fallo, rojo lento (más de 1,4 veces la media
#     sin repostar), raya con la media; contador del viaje y medias.
#   - ESTE SISTEMA (cuerpos, estaciones, portanaves, valiosos y FENÓMENO NOTABLE parpadeando), DISIPADORES (un cuadrado
#     por disipador) y ÚLTIMA DISCONFORMIDAD de VISION.
#   - RUTA (la de la v2.8) con SPANSH: punto N de M, barra y siguiente punto.
#   - REGISTRO y botones INICIAR, PAUSA / SEGUIR (nuevo: el panel se lo manda al autosalto, puerto 47806) y PARAR.
# Interruptores en ALERTAS: AUTOSALTO: PANTALLA NUEVA (apagado = la de la v2.9), DELANTE, GRÁFICA DE SALTOS,
# ESTE SISTEMA / DISIPADORES / VISION y SPANSH. Sin CPU extra: se dibuja con los paquetes del autosalto (1/s).
# Con un autosalto anterior (sin estos datos) los cuadros nuevos salen con «—».

EV_LIST.append(("asnueva", "AUTOSALTO: PANTALLA NUEVA"))
EV_LIST.append(("asdelante", "AUTOSALTO: DELANTE (MIRA)"))
EV_LIST.append(("asgraf", "AUTOSALTO: GRÁFICA DE SALTOS"))
EV_LIST.append(("assis", "AUTOSALTO: SISTEMA, DISIPADORES Y VISION"))
EV_LIST.append(("asspansh", "AUTOSALTO: RUTA SPANSH"))
AS28_PROCS = AS28_PROCS + (("5", "NEUTRONES"),)
AS_ORD_PORT = 47806
A10_ROSA, A10_MAG, A10_NAR = (230, 70, 150), (255, 48, 255), (239, 108, 0)
A10_DEL = {"ESTRELLA": (198, 40, 40), "dentro del aro": (173, 20, 87), "libre": (46, 125, 50),
           "resplandor": A10_NAR, "SALTANDO": (21, 101, 192)}

def a10_on(k):
    return (cfg.get("ev") or {}).get(k, True)

def a10_mmss(s):
    if s is None:
        return "—"
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"

def a10_caja(L, r, titulo, dch=None, col=None):
    r = pygame.Rect(r)
    col = col or ORANGE
    pygame.draw.rect(L, col, r, 2, border_radius=6)
    if titulo:
        w = tw_(F["tiny"], titulo) + 16
        pygame.draw.rect(L, BLACK, (r.x + 12, r.y - 9, w, 18))
        put(L, F["tiny"], titulo, (r.x + 20, r.y - 9), col)
    if dch:
        w = tw_(F["tiny"], dch) + 16
        pygame.draw.rect(L, BLACK, (r.right - 12 - w, r.y - 9, w, 18))
        put(L, F["tiny"], dch, (r.right - 20, r.y - 9), (170, 160, 150), anchor="topright")

def a10_boton(L, r, txt, col, filled, clave, accion):
    r = pygame.Rect(r)
    lit = flash.get((230, clave), 0) > time.time()
    if filled or lit:
        pygame.draw.rect(L, WHITE if lit else col, r, border_radius=8)
        put(L, F["btn"], txt, r.center, BLACK, r.w - 12, "center")
    else:
        pygame.draw.rect(L, col, r, 3, border_radius=8)
        put(L, F["btn"], txt, r.center, col, r.w - 12, "center")
    lz_hit(r, *accion)

def as_orden_directa(orden):
    """v2.10: PAUSA / SEGUIR van directos al autosalto (puerto 47806 del PC): acepta órdenes de la IP del panel."""
    pc = pc_addr()
    if not pc:
        set_alert("NO SÉ LA IP DEL PC", "el sender no está enviando", RED, 3)
        return
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.sendto(orden.encode(), (pc, AS_ORD_PORT))
        so.close()
        AS["log"].append(time.strftime("%H:%M:%S") + " [PANEL] " + orden)
    except OSError as e:
        set_alert("NO SE PUDO MANDAR", str(e)[:40], RED, 3)

def _a10_acc(acc, X, Y):
    now = time.time()
    k = acc[1]
    tap_flash((230, k))
    est = as_estado(now)
    if k == "pausa":
        if not est[2] or "pausa" not in (AS["st"] or {}):
            set_alert("SIN PAUSA", "autosalto parado o anterior a la v2.0 beta 4", ORANGE, 3)
            return
        st = AS["st"] or {}
        as_orden_directa("SEGUIR" if (st.get("pausa") or st.get("pausa_p")) else "PAUSA")
    elif k == "iniciar":
        tap_autosalto(AS_BTN["iniciar"].centerx, AS_BTN["iniciar"].centery)
    elif k == "parar":
        tap_autosalto(AS_BTN["parar"].centerx, AS_BTN["parar"].centery)

LZ_ACC["as10"] = _a10_acc

# ---------------------------------------------------------------------------------------------------------------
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
    put(L, F["btn"], f"SALTO {n} / {tot}" if tot else "SALTO —", (x, y), WHITE if activo else ORANGE)
    dest, cls = st.get("dest"), st.get("clase") or ""
    xd = 760
    y2 = y + hb + 2
    xx = x0 + put(L, F["small"], ("hacia " + dest.upper()) if dest else "sin ruta", (x0, y2), WHITE if dest else DIM,
                  xd - x0 - 250) + 14
    if cls:
        neu = cls[:1] == "N" and st.get("neu")
        pel, rep = cls.startswith(AS_PELIG), as_repostable(cls)
        put(L, F["small"], f"estrella {cls} · " + ("NEUTRONES" if neu else "PELIGROSA" if pel else
            "REPOSTABLE" if rep else "no repostable"), (xx, y2), BLUE if neu else RED if pel else GREEN if rep else DIM,
            xd - xx - 16)
    if AS["st"] is not None:
        put(L, F["tiny"], f"{st.get('v', '')} · hace {max(0, int(now - AS['t']))} s", (xd - 16, y + 4), DIM,
            anchor="topright")
    # combustible y temperatura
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

A10_CORTAS = {"Buscando repostable en el mapa": "Busca repostable", "Buscando la estrella para repostar": "Busca la estrella",
              "Trazando desvio a repostar": "Desvío a repostar", "Esperando ruta a mano": "Espera tu ruta",
              "Proceso 3: escapando de la estrella": "Escapando", "Yendo al fleet carrier": "Va al portanaves",
              "Fleet carrier: en pausa": "Pausa: portanaves"}

def a10_fase_txt(fase, seg, normal, ancho):
    """La fase con sus segundos. Si no cabe, sin lo normal o con el nombre corto: los segundos se ven siempre."""
    fc = fase.split(": ", 1)[1] if fase.lower().startswith("proceso ") and ": " in fase else fase
    t = "" if seg is None else f" · {seg} s"
    op = [fc + t + (f" (normal {normal:.0f} s)" if normal else ""), fc + t, A10_CORTAS.get(fase, fc) + t]
    return next((o for o in op if tw_(F["small"], o) <= ancho), op[-1])

A10_PCOL = {"1": GREEN, "2": YELLOW, "3": RED, "4": PURPLE, "5": BLUE}

def a10_proceso(L, x0, x1, y, h, st, now):
    a10_caja(L, (x0, y, x1 - x0, h), "PROCESO")
    x = x0 + 14
    cols = A10_PCOL
    yc = y + h // 2
    hs = F["tiny"].get_height()
    for n_, lab, act in as28_fichas(st):                 # v2.14: los 9 procesos (parte 83)
        w = tw_(F["tiny"], lab) + 14
        r = pygame.Rect(x, yc - hs // 2 - 5, w, hs + 10)
        if act and not st.get("fin"):
            pygame.draw.rect(L, cols[n_], r, border_radius=6)
            put(L, F["tiny"], lab, r.center, BLACK, anchor="center")
        else:
            pygame.draw.rect(L, DIM, r, 2, border_radius=6)
            put(L, F["tiny"], lab, r.center, DIM, anchor="center")
        x += w + 6
    # cuadros de la derecha: VISION IA y SOBRECARGAS
    xr = x1 - 10
    wv = 104
    rv = pygame.Rect(xr - wv, y + 8, wv, h - 16)
    pygame.draw.rect(L, (26, 35, 126), rv, border_radius=6)
    put(L, F["tiny"], "VISION IA", (rv.centerx, rv.y + 2), (180, 190, 255), anchor="midtop")
    v = st.get("vision")
    put(L, F["small"], str(v) if isinstance(v, int) else "—", (rv.centerx, rv.bottom - 2),
        WHITE if isinstance(v, int) else DIM, anchor="midbottom")
    xr = rv.x - 10
    if st.get("neu") or st.get("sobre"):
        so, sr, rc = st.get("sobre") or 0, st.get("sobre_rep") or 0, st.get("rep_cada") or 25
        txt = f"x{so}" + (f" · {sr} / {rc}" if st.get("rep_on") else "")
        ws = max(tw_(F["small"], txt), tw_(F["tiny"], "SOBRECARGAS")) + 20
        rs = pygame.Rect(xr - ws, y + 8, ws, h - 16)
        pygame.draw.rect(L, BLUE, rs, 2, border_radius=6)
        put(L, F["tiny"], "SOBRECARGAS", (rs.centerx, rs.y + 2), BLUE, anchor="midtop")
        put(L, F["small"], txt, (rs.centerx, rs.bottom - 2), WHITE if so else DIM, anchor="midbottom")
        xr = rs.x - 10
    # FASE con sus segundos (como la v2.8)
    fase = st.get("fase") or ""
    if fase:
        x += 10
        put(L, F["tiny"], "FASE", (x, y + 6), DIM)
        seg = int(now - AS_FT["t0"]) if AS_FT["fase"] == fase and AS_FT["t0"] else 0
        lento = as28_lento(fase, seg) and not st.get("fin")
        s, n = AS_FT["med"].get(fase, (0.0, 0))
        txt = a10_fase_txt(fase, None if st.get("fin") else seg, s / n if lento else 0, xr - x - 8)
        put(L, F["small"], txt, (x, y + 6 + F["tiny"].get_height()),
            (RED if int(now * 2) % 2 else ORANGE) if lento else WHITE, xr - x - 8)

def a10_delante(L, x0, x1, y, h, st, now):
    de = st.get("del")
    r = pygame.Rect(x0, y, x1 - x0, h)
    pygame.draw.rect(L, A10_DEL.get(de, (66, 66, 66)), r, border_radius=6)
    txt = "DELANTE: " + (de or "—").upper()
    put(L, F["btn"], txt, (x0 + 14, r.centery), WHITE, 640, anchor="midleft")
    if "mira_e" in st:
        put(L, F["small"], f"este salto: estrella delante {st.get('mira_e') or 0:.1f} s · dentro del aro "
            f"{st.get('mira_a') or 0:.1f} s".replace(".", ","), (x1 - 14, r.centery), WHITE, anchor="midright")

def a10_grafica(L, r, st):
    ns, dist, segv, gasto = st.get("saltos") or 0, st.get("dist") or 0.0, st.get("seg") or 0, st.get("gasto") or 0.0
    media = st.get("media") or (segv / ns if ns else None)
    msr = st.get("media_sr")
    if msr is None and AS_SR["cuenta"]:
        msr = AS_SR["suma"] / AS_SR["cuenta"]
    a10_caja(L, r, "ÚLTIMOS 20 SALTOS", f"media {a10_mmss(media)} · sin repostar {a10_mmss(msr)}")
    x0, x1 = r.x + 16, r.right - 16
    # contador del viaje en una línea
    ht, hs = F["tiny"].get_height(), F["small"].get_height()
    y = r.y + 14
    vals = (("saltos", str(ns)), ("al", f"{dist:.0f}"), ("", a10_mmss(segv)),
            ("al/s", f"{dist / ns:.1f}".replace(".", ",") if ns else "—"),
            ("t/s", f"{gasto / ns:.2f}".replace(".", ",") if ns else "—"))
    cw = (x1 - x0) / len(vals)
    for i, (lab, val) in enumerate(vals):
        cx = int(x0 + i * cw)
        xx = cx + put(L, F["small"], val, (cx, y), WHITE if val != "—" else DIM, cw - 40) + 5
        if lab:
            put(L, F["tiny"], lab, (xx, y + hs - ht - 1), DIM)
    hist = st.get("hist")
    leg_y = r.bottom - ht - 10
    base, top = leg_y - 8, y + hs + 26
    pygame.draw.line(L, DIM, (x0, base), (x1, base), 2)
    if hist is None:
        put(L, F["small"], "— (el autosalto v2.0 beta 4 manda los saltos)", ((x0 + x1) // 2, (top + base) // 2), DIM,
            x1 - x0, anchor="center")
        return
    if not hist:
        put(L, F["small"], "sin saltos todavía", ((x0 + x1) // 2, (top + base) // 2), DIM, anchor="center")
    ref = msr or media
    tope = max([h[0] for h in hist] + [(ref or 0) * 1.6, 1])
    paso = (x1 - x0) / 20.0
    for i, h in enumerate(hist[-20:]):
        t_, rep, fal = (list(h) + [0, 0, 0])[:3]
        col = YELLOW if rep else A10_NAR if fal else RED if ref and t_ > 1.4 * ref else GREEN
        hh = max(3, int((base - top) * t_ / tope))
        bx = int(x0 + i * paso)
        pygame.draw.rect(L, col, (bx, base - hh, int(paso) - 6, hh))
        if col != GREEN:                                  # el tiempo solo en las que se salen de lo normal
            put(L, F["tiny"], a10_mmss(t_), (bx + (int(paso) - 6) // 2, base - hh - ht), col, 80, anchor="midtop")
    if ref:
        ym = base - int((base - top) * ref / tope)
        for xx in range(x0, x1, 14):
            pygame.draw.line(L, (170, 160, 150), (xx, ym), (min(xx + 7, x1), ym), 1)
    x = x0
    for txt, col in (("normal", GREEN), ("repostó", YELLOW), ("fallo", A10_NAR), ("lento", RED)):
        pygame.draw.rect(L, col, (x, leg_y + 3, 14, ht - 6))
        x += 20 + put(L, F["tiny"], txt, (x + 20, leg_y), col) + 20
    if st.get("mejor") is not None:
        put(L, F["tiny"], f"mejor {a10_mmss(st.get('mejor'))} · peor {a10_mmss(st.get('peor'))}", (x1, leg_y), DIM,
            anchor="topright")

def a10_sistema(L, r, st, now):
    sis = st.get("sis")
    fe = (list(sis or []) + [0] * 5)[4]
    a10_caja(L, r, "ESTE SISTEMA")
    if fe:                                                # FENÓMENO NOTABLE parpadeando en la cabecera
        on = int(now * 2) % 2
        txt = f"FENÓMENO NOTABLE x{fe}"
        w = tw_(F["tiny"], txt) + 20
        rr = pygame.Rect(r.right - 14 - w, r.y - 11, w, F["tiny"].get_height() + 4)
        pygame.draw.rect(L, (42, 0, 51) if on else BLACK, rr, border_radius=5)
        pygame.draw.rect(L, A10_MAG if on else (85, 0, 102), rr, 2, border_radius=5)
        put(L, F["tiny"], txt, rr.center, A10_MAG if on else (150, 40, 160), anchor="center")
    hs = F["small"].get_height()
    if not sis:
        put(L, F["small"], "—", r.center, DIM, anchor="center")
        return
    cu, es, fc, va, fe = (list(sis) + [None] * 5)[:5]
    fil = (("Cuerpos", cu, CYAN), ("Estaciones", es, YELLOW), ("Portanaves", fc, GREEN), ("Valiosos", va, GREEN))
    cw = (r.w - 32) // 2
    for i, (n_, v_, c_) in enumerate(fil):
        x, y = r.x + 16 + (i % 2) * (cw + 8), r.y + 12 + (i // 2) * (hs + 4)
        put(L, F["small"], n_, (x, y), WHITE)
        put(L, F["btn"], "—" if v_ is None else str(v_), (x + cw - 10, y - 3), c_ if v_ else DIM, anchor="topright")

def a10_disipadores(L, r, st):
    q, tot, fu = (list(st.get("dis") or []) + [None] * 3)[:3]
    a10_caja(L, r, "DISIPADORES", {"diario": "del diario", "manual": "a mano"}.get(fu))
    hs = F["small"].get_height()
    y = r.y + (r.h - hs) // 2 + 2
    if q is None:
        put(L, F["small"], "— (ponlos en el lanzador, Configurar)", (r.x + 16, y), DIM, r.w - 32)
        return
    tot = max(tot or q, q)
    lado = hs - 4
    for k in range(min(tot, 12)):
        bx = r.x + 16 + k * (lado + 8)
        if k < q:
            pygame.draw.rect(L, RED if q == 0 else ORANGE if q == 1 else BLUE, (bx, y + 2, lado, lado))
        else:
            pygame.draw.rect(L, DIM, (bx, y + 2, lado, lado), 2)
    put(L, F["small"], f"{q} de {tot}", (r.right - 16, y), RED if q == 0 else ORANGE if q == 1 else BLUE,
        anchor="topright")

def a10_duda(L, r, st):
    a10_caja(L, r, "ÚLTIMA DISCONFORMIDAD VISION")
    du = st.get("duda")
    hs = F["small"].get_height()
    y = r.y + (r.h - hs) // 2 + 2
    if not du:
        put(L, F["small"], "ninguna" if "duda" in st else "—", (r.x + 16, y), DIM)
        return
    hora, pit, yaw, det = (list(du) + [None] * 4)[:4]
    x = r.x + 16 + put(L, F["small"], hora or "?", (r.x + 16, y), DIM) + 12
    put(L, F["small"], f"IA: cab. {pit or 0:+.0f} · guiñ. {yaw or 0:+.0f} · " + ("detrás" if det else "delante"),
        (x, y), (159, 168, 218), r.right - x - 12)

def a10_ruta(L, r, d, st, now):
    route = d.get("route") or []
    nodes = [(d.get("system") or "?", d.get("curstar") or "")] + [tuple(x[:2]) for x in route[:8]]
    tot, sal = st.get("total") or 0, st.get("salto") or 0
    quedan = (tot - sal) if tot else (d.get("routen") or len(route))
    ns, segv = st.get("saltos") or 0, st.get("seg") or 0
    eta = None
    if quedan > 0 and ns >= 2 and segv:
        eta = f"quedan {quedan} · llegas " + time.strftime("%H:%M", time.localtime(now + quedan * segv / ns))
    elif quedan > 0:
        eta = f"quedan {quedan}"
    sp = st.get("sp") if a10_on("asspansh") else None
    a10_caja(L, r, "RUTA", eta)
    x0 = r.x + 30
    xf = r.x + (r.w * 0.52 if sp else r.w - 30)
    cy = r.y + r.h // 2 - 6
    ht = F["tiny"].get_height()
    if len(nodes) < 2:
        put(L, F["small"], "sin ruta en el juego", (x0, cy - 10), DIM)
    else:
        kinds = [_as28_kind(c) for _n, c in nodes]
        seco = [False] * len(nodes)
        i = 1
        while i < len(nodes):
            j = i
            while j < len(nodes) and kinds[j] not in ("ok", "?"):
                j += 1
            if j - i >= AS28_SECO:
                for k in range(i, j):
                    seco[k] = True
            i = j + 1
        rep = as28_prevision(st, nodes)
        neu = st.get("neu")
        step = (xf - x0) / max(1, len(nodes) - 1)
        xs = [int(x0 + i * step) for i in range(len(nodes))]
        for i, (k, (_n, c)) in enumerate(zip(kinds, nodes)):
            cl = (c or "?").split("_")[0]
            col = {"ok": YELLOW, "pel": RED, "p4": PURPLE}.get(k, DIM)
            if neu and cl[:1] == "N":
                col = BLUE
            if i < len(nodes) - 1:
                pygame.draw.line(L, RED if seco[i] or seco[i + 1] else DIM, (xs[i] + 14, cy), (xs[i + 1] - 14, cy), 2)
            pygame.draw.circle(L, col, (xs[i], cy), 11)
            if i == 0:
                pygame.draw.circle(L, WHITE, (xs[i], cy), 16, 3)
            if rep == i:
                pygame.draw.circle(L, GREEN, (xs[i], cy), 19, 3)
            lab = cl[:3] + (" P4" if k == "p4" else "!" if k == "pel" and not (neu and cl[:1] == "N") else "")
            put(L, F["tiny"], lab, (xs[i], cy + 18), GREEN if rep == i else col, int(step) + 10, anchor="midtop")
    if sp:
        xs_ = int(xf) + 40
        n_, h_, sig = sp.get("n") or 0, sp.get("h") or 0, sp.get("sig")
        y = r.y + 14
        xx = xs_ + put(L, F["small"], "SPANSH", (xs_, y), ORANGE) + 14
        xx += put(L, F["small"], f"punto {h_} de {n_}", (xx, y), WHITE) + 16
        bar = pygame.Rect(xx, y + 6, r.right - 20 - xx, F["small"].get_height() - 12)
        if bar.w > 30:
            pygame.draw.rect(L, DIM, bar, 2)
            if n_:
                pygame.draw.rect(L, ORANGE, (bar.x + 3, bar.y + 3, int((bar.w - 6) * min(1, h_ / n_)), bar.h - 6))
        put(L, F["small"], ("siguiente: " + sig) if sig else "fin de la ruta de Spansh",
            (xs_, y + F["small"].get_height() + 6), YELLOW, r.right - 20 - xs_)

def a10_registro(L, r):
    a10_caja(L, r, "REGISTRO")
    hs = F["small"].get_height() + 2
    n = max(1, (r.h - 20) // hs)
    lineas = list(AS["log"])[-n:]
    y = r.y + 12
    if not lineas:
        put(L, F["small"], "el registro del autosalto sale aquí", (r.x + 16, y), DIM)
    for i, ln_ in enumerate(lineas):
        c_ = WHITE if i == len(lineas) - 1 else (150, 150, 150)
        lo = ln_.lower()
        if "[panel]" in lo or "[pc]" in lo:
            c_ = BLUE
        elif any(k in lo for k in ("emergencia", "error", "interdic", "casco", "peligro")):
            c_ = RED
        elif any(k in lo for k in ("calor", "disipador", "pausa", "combustible bajo")):
            c_ = A10_NAR
        elif "neutron" in lo or "sobrecarga" in lo or "chorro" in lo:
            c_ = BLUE if i == len(lineas) - 1 else (90, 140, 200)
        put(L, F["small"], ln_, (r.x + 16, y + i * hs), c_, r.w - 32)

def lv_autosalto_v210(L, area, d, flags, now):
    st = AS["st"] or {}
    d = d or {}
    x0, x1 = area.x + 10, area.right - 10
    y = area.y + 4
    a10_arriba(L, x0, x1, y, st, now)
    y += F["btn"].get_height() + F["small"].get_height() + 16
    hp = max(58, F["small"].get_height() + 30)
    a10_proceso(L, x0, x1, y, hp, st, now)
    y += hp + 10
    if a10_on("asdelante"):
        hd = F["btn"].get_height() + 8
        a10_delante(L, x0, x1, y, hd, st, now)
        y += hd + 16
    else:
        y += 8
    # botones abajo a la derecha, registro a su izquierda, ruta encima
    hb = F["btn"].get_height() + 18
    bw = 270
    yb = area.bottom - 3 * hb - 16
    activo = as_estado(now)[2]
    sure = now < AS["sure"]
    bx = x1 - bw
    a10_boton(L, (bx, yb, bw, hb), "¿SEGURO? TOCA" if sure else "INICIAR", DIM if activo else GREEN, sure,
              "iniciar", ("as10", "iniciar"))
    pz = st.get("pausa") or st.get("pausa_p")
    a10_boton(L, (bx, yb + hb + 8, bw, hb), "SEGUIR" if pz else "PAUSA", GREEN if pz else A10_NAR if "pausa" in st
              else DIM, activo and "pausa" in st, "pausa", ("as10", "pausa"))
    a10_boton(L, (bx, yb + 2 * (hb + 8), bw, hb), "PARAR", RED, activo, "parar", ("as10", "parar"))
    hr = F["small"].get_height() * 2 + 44
    rr = pygame.Rect(x0, yb - hr - 22, x1 - x0, hr)
    a10_ruta(L, rr, d, st, now)
    a10_registro(L, pygame.Rect(x0, yb, bx - 12 - x0, area.bottom - yb - 4))
    # centro: gráfica y columna derecha
    yc, yc1 = y, rr.y - 22
    xr = x0 + int((x1 - x0) * 0.60)
    if a10_on("assis"):
        gr = pygame.Rect(x0, yc, xr - 12 - x0, yc1 - yc)
        hs = F["small"].get_height()
        h_sis = 2 * (hs + 4) + 20
        h_dis = hs + 20
        h_du = hs + 20
        libre = yc1 - yc - h_sis - h_dis - h_du
        gap = max(14, libre // 2)
        ys = yc
        a10_sistema(L, pygame.Rect(xr, ys, x1 - xr, h_sis), st, now); ys += h_sis + gap
        a10_disipadores(L, pygame.Rect(xr, ys, x1 - xr, h_dis), st); ys += h_dis + gap
        a10_duda(L, pygame.Rect(xr, ys, x1 - xr, min(h_du, yc1 - ys)), st)
    else:
        gr = pygame.Rect(x0, yc, x1 - x0, yc1 - yc)
    if a10_on("asgraf"):
        a10_grafica(L, gr, st)
    else:
        a10_caja(L, gr, "CONTADOR DEL VIAJE")
        ns, dist, segv = st.get("saltos") or 0, st.get("dist") or 0.0, st.get("seg") or 0
        put(L, F["num"], f"{ns} saltos · {dist:.0f} al · {a10_mmss(segv)}", gr.center, WHITE, gr.w - 30, "center")

_lz_as_v29 = LZ_PANEL.get(230)

def _lz_as_v210(L, area, d, flags, now):
    if not a10_on("asnueva") or _lz_as_v29 is None:
        return _lz_as_v29(L, area, d, flags, now)
    return lv_autosalto_v210(L, area, d, flags, now)

LZ_PANEL[230] = _lz_as_v210

CHANGES.append(("2.10", "AUTOSALTO a 1280x800: PROCESO 5 NEUTRONES y SOBRECARGAS, DELANTE (mira), gráfica de los ÚLTIMOS 20 SALTOS, ESTE SISTEMA, DISIPADORES, última disconformidad VISION, RUTA SPANSH y botón PAUSA / SEGUIR; necesita el autosalto v2.0 beta 4; cada parte se apaga en ALERTAS"))
PANEL_VER = "v2.10 · 12/12/2026 14:30"
