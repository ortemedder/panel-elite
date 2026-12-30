# Panel v2.8 «AUTOSALTO: proceso y ruta» (parte 75) · el sender no cambia (v1.0b25) ni el autosalto
# En 3 NAVEGACIÓN > AUTOSALTO, entre los contadores y el registro, dos líneas delgadas:
#   PROCESO: 1 NORMAL · 2 REPOSTAR · 3 ESCAPE (de la estrella) · 4 ENANA (marrón) (el activo resaltado, campo «proc» del
#     autosalto) y la FASE con el tiempo que lleva en ella. Si lleva más del doble de lo normal para esa fase
#     (media de las veces anteriores, desde 3 veces y más de 15 s) se pone en rojo: puede estar atascado.
#   RUTA: el sistema actual y los 8 siguientes con la letra de su estrella:
#     amarillo = repostable, gris = no, rojo = enana blanca o neutrones, P4 = enana marrón (L, T, Y: proceso 4).
#     - Anillo verde: donde se prevé que pare a repostar (proceso 2): combustible menos el gasto medio por salto,
#       en la primera estrella repostable con menos del 40 % (REPOSTAR_SI del autosalto).
#     - TRAMO SECO: 5 o más seguidos sin estrella repostable, la línea en rojo.
#     - Al final: saltos que quedan y hora de llegada (saltos que quedan x media de tiempo por salto).
#   El registro pasa a 4 líneas y los botones son algo más bajos. Se apaga en ALERTAS > AUTOSALTO: PROCESO Y RUTA
#   (vuelve la pantalla de la v2.7). Sin CPU extra: se dibuja con los paquetes del autosalto (1/s).

EV_LIST.append(("asruta", "AUTOSALTO: PROCESO Y RUTA"))
AS28_REPOSTAR_SI = 0.40
AS28_SECO = 5
AS28_PROCS = (("1", "NORMAL"), ("2", "REPOSTAR"), ("3", "ESCAPE"), ("4", "ENANA"))
AS28_SIN_MEDIA = ("en pausa", "parado", "terminado", "destino alcanzado", "no veo la brujula",
                  "fleet carrier: en pausa", "parada de emergencia")
AS_FT = {"fase": None, "t0": 0.0, "med": {}}
_AS_BTN_V27 = {k: pygame.Rect(r) for k, r in AS_BTN.items()}

def as28_on():
    return (cfg.get("ev") or {}).get("asruta", True)

_as_medir_v28 = _as_medir

def _as_medir(st):
    _as_medir_v28(st)
    f, now = (st.get("fase") or ""), time.time()
    if f != AS_FT["fase"]:
        prev, dur = AS_FT["fase"], now - AS_FT["t0"]
        if prev and prev.lower() not in AS28_SIN_MEDIA and 0 < dur < 900 and AS_FT["t0"]:
            s, n = AS_FT["med"].get(prev, (0.0, 0))
            AS_FT["med"][prev] = (s + dur, n + 1)
        AS_FT["fase"], AS_FT["t0"] = f, now

def as28_lento(fase, seg):
    s, n = AS_FT["med"].get(fase, (0.0, 0))
    return n >= 3 and seg > 15 and seg > 2 * (s / n)

def _as28_kind(c):
    c = (c or "").split("_")[0]
    if c[:1] in ("L", "T", "Y") and c not in ("TTS",):
        return "p4"
    k = star_kind(c)
    return {"neu": "pel", "wd": "pel"}.get(k, k)

def as28_prevision(st, nodes):
    """Índice del nodo donde se prevé repostar (proceso 2), o None."""
    if st.get("proc") == 2:
        return 0
    fuel, cap, ns, gasto = st.get("fuel"), st.get("cap"), st.get("saltos") or 0, st.get("gasto") or 0.0
    if fuel is None or not cap or ns < 2 or gasto <= 0:
        return None
    g, f = gasto / ns, float(fuel)
    for i in range(1, len(nodes)):
        f -= g
        if _as28_kind(nodes[i][1]) == "ok" and f / cap < AS28_REPOSTAR_SI:
            return i
    return None

def as28_fichas(st):
    """Las fichas de PROCESO: [(número, texto, encendida)]."""
    return [(n_, f"{n_} {t_}", str(st.get("proc")) == n_) for n_, t_ in AS28_PROCS]

def as28_lineas(surf, d, st, now, y):
    """Dibuja PROCESO y RUTA desde y; devuelve la y de debajo."""
    x0, x1 = 8, W - 8
    pygame.draw.line(surf, DIM, (x0, y), (x1, y)); y += 2
    # --- PROCESO ---
    put(surf, F["tiny"], "PROCESO", (x0, y), ORANGE)
    x = x0 + 52
    for n_, lab, act in as28_fichas(st):                 # v2.14: los 9 procesos (parte 83)
        tw = tw_(F["tiny"], lab)
        if act:
            pygame.draw.rect(surf, YELLOW, (x - 2, y - 1, tw + 4, 11))
            put(surf, F["tiny"], lab, (x, y), BLACK)
        else:
            put(surf, F["tiny"], lab, (x, y), DIM)
        x += tw + 6
    fase = st.get("fase") or ""
    if fase and not st.get("fin"):
        seg = int(now - AS_FT["t0"]) if AS_FT["fase"] == fase and AS_FT["t0"] else 0
        lento = as28_lento(fase, seg)
        s, n = AS_FT["med"].get(fase, (0.0, 0))
        txt = f"{fase} · {seg} s" + (f" (normal {s / n:.0f} s)" if lento else "")
        put(surf, F["tiny"], txt, (x1, y), RED if lento and int(now * 2) % 2 else YELLOW if not lento else ORANGE,
            max(40, x1 - x - 6), anchor="topright")
    y += 12
    # --- RUTA ---
    route = d.get("route") or []
    nodes = [(d.get("system") or st.get("sist") or "?", d.get("curstar") or "")] + [tuple(r[:2]) for r in route[:8]]
    put(surf, F["tiny"], "RUTA", (x0, y + 1), ORANGE)
    if len(nodes) < 2:
        put(surf, F["tiny"], "sin ruta en el juego", (x0 + 52, y + 1), DIM)
        return y + 14
    tot, sal = st.get("total") or 0, st.get("salto") or 0
    quedan = (tot - sal) if tot else (d.get("routen") or len(route))
    ns, segv = st.get("saltos") or 0, st.get("seg") or 0
    eta = ""
    if quedan > 0 and ns >= 2 and segv:
        eta = f"{quedan} · llegas " + time.strftime("%H:%M", time.localtime(now + quedan * segv / ns))
    elif quedan > 0:
        eta = f"quedan {quedan}"
    ew = tw_(F["tiny"], eta) + 8 if eta else 0
    a, b = x0 + 56, x1 - ew - 26
    step = (b - a) / max(1, len(nodes) - 1)
    xs = [int(a + i * step) for i in range(len(nodes))]
    cy = y + 6
    kinds = [_as28_kind(c) for _n, c in nodes]
    seco = [False] * len(nodes)          # tramo seco: AS28_SECO o más seguidos sin repostable
    i = 1
    while i < len(nodes):
        j = i
        while j < len(nodes) and kinds[j] != "ok" and kinds[j] != "?":
            j += 1
        if j - i >= AS28_SECO:
            for k in range(i, j):
                seco[k] = True
        i = j + 1
    rep = as28_prevision(st, nodes)
    for i, (k, (_n, c)) in enumerate(zip(kinds, nodes)):
        col = {"ok": YELLOW, "no": DIM, "?": DIM, "pel": RED, "p4": DIM}.get(k, DIM)
        r = 3 if i == 0 else 2
        pygame.draw.circle(surf, col, (xs[i], cy), r)
        if i == 0:
            pygame.draw.circle(surf, ORANGE, (xs[i], cy), r + 2, 1)
        if rep == i:
            pygame.draw.circle(surf, GREEN, (xs[i], cy), r + 3, 1)
        lab = (c or "?").split("_")[0][:3] + (" P4" if k == "p4" else "!" if k == "pel" else "")
        put(surf, F["tiny"], lab, (xs[i] + 5, cy - 5), GREEN if rep == i else col, max(8, int(step) - 9))
        if i < len(nodes) - 1:                           # línea hasta el siguiente, sin pisar la letra
            xa = xs[i] + 7 + min(tw_(F["tiny"], lab), max(8, int(step) - 9))
            if xa < xs[i + 1] - 4:
                pygame.draw.line(surf, RED if seco[i] or seco[i + 1] else DIM, (xa, cy), (xs[i + 1] - 4, cy), 1)
    if eta:
        put(surf, F["tiny"], eta, (x1, cy - 5), WHITE, anchor="topright")
    return y + 14

_view_autosalto_v28 = view_autosalto

def view_autosalto(surf, d, flags, now):
    if not as28_on():
        for k, r in _AS_BTN_V27.items():
            AS_BTN[k].update(r)
        return _view_autosalto_v28(surf, d, flags, now)
    for k in AS_BTN:                                     # botones un poco más bajos
        AS_BTN[k].update(_AS_BTN_V27[k].x, H - 32, _AS_BTN_V27[k].w, 28)
    keep = AS["log"]
    AS["log"] = deque()                                  # la v2.7 dibuja todo menos el registro
    try:
        _view_autosalto_v28(surf, d, flags, now)
    finally:
        AS["log"] = keep
    st = AS["st"] or {}
    # tapar lo que la v2.7 deja entre los contadores y los botones (registro vacío y su pista)
    pygame.draw.rect(surf, BLACK, (0, TOP + 151, W, H - 32 - (TOP + 151)))
    y = as28_lineas(surf, d or {}, st, now, TOP + 151)
    pygame.draw.line(surf, DIM, (8, y), (W - 8, y)); y += 3
    lineas = list(keep)[-4:]
    if not lineas:
        put(surf, F["tiny"], "el registro del autosalto sale aquí", (8, y), DIM)
    for i, ln_ in enumerate(lineas):
        c_ = WHITE if i == len(lineas) - 1 else (150, 150, 150)
        if "[PANEL]" in ln_ or "[PC]" in ln_:
            c_ = BLUE
        put(surf, F["tiny"], ln_, (8, y + i * 12), c_, W - 16)

VIEWS[230] = view_autosalto
LZ_PANEL[230] = lz_adaptada(230)

CHANGES.append(("2.8", "AUTOSALTO: línea PROCESO (1 NORMAL, 2 REPOSTAR, 3 ESCAPE, 4 ENANA) con la fase y su tiempo (rojo si tarda el doble de lo normal) y línea RUTA con la estrella de los siguientes sistemas, parada de repostaje prevista, TRAMO SECO y hora de llegada; ALERTAS > AUTOSALTO: PROCESO Y RUTA"))
PANEL_VER = "v2.8 · 08/12/2026 13:30"
