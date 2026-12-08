# Panel v2.6b (cierre de la v2.6) · sender v1.0b25
# - MAPA de EXOBIOLOGÍA: las especies terminadas se quedan marcadas con sus 3 muestras (1, 2, 3) en color apagado
#   y «OK nombre», hasta que dejas el planeta. Se apaga en ALERTAS > «MAPA EXOBIO: MUESTRAS TERMINADAS».
#   (b2_mapa de la parte 59 redefinida; los datos «hechas» llegan del sender b25)
BIO_HECHA = (95, 75, 125)
BIO_HECHA_L = (60, 50, 80)

def b2_mapa(Z, d, flags, now):
    d = d or {}
    b = d.get("bio") or {}
    rng = b.get("range") or 100
    esc_m = rng * (1.25, 2.5, 5.0)[BH["zoom"] % 3]          # metros del centro al borde corto
    a = c2_marco(Z, f"MAPA · {fmt_m(round(esc_m * 2))}", (b.get("body") or "").upper() or None)
    r = pygame.Rect(a.x - 14, a.y - 10, a.w + 28, a.h + 20)
    lat, lon, R = b.get("lat"), b.get("lon"), b.get("R")
    if lat is None or not R:
        put(Z, F["btn"], "Sin posición en el planeta", r.center, DIM, r.w - 20, anchor="center")
        return
    k = math.cos(math.radians(lat))
    def xy(p):
        return (R * math.radians(p[1] - lon) * k, R * math.radians(p[0] - lat))
    sc = min(r.w, r.h) / 2 / esc_m
    cx, cy = r.centerx, r.centery
    def scr(p):
        return (int(cx + p[0] * sc), int(cy - p[1] * sc))
    old = Z.get_clip()
    Z.set_clip(r)
    gc = tuple(max(18, c // 3) for c in DIM[:3])
    step = next((s_ for s_ in MAP_STEPS if esc_m * 2 / s_ <= 8), MAP_STEPS[-1])
    g = 0
    while g * sc <= r.w:
        for sgn in (1, -1):
            pygame.draw.line(Z, gc, (cx + sgn * g * sc, r.y), (cx + sgn * g * sc, r.bottom))
            pygame.draw.line(Z, gc, (r.x, cy + sgn * g * sc), (r.right, cy + sgn * g * sc))
        g += step
    trail = [scr(xy(p)) if p is not None else None for p in track["pts"][-400:]]
    for i in range(1, len(trail)):
        if trail[i - 1] and trail[i]:
            pygame.draw.line(Z, (120, 60, 0), trail[i - 1], trail[i], 2)
    # v2.6b: especies terminadas en este planeta, con sus 3 muestras, en color apagado hasta dejar el planeta
    if ev_on("biohechas"):
        for h_ in (b.get("hechas") or []):
            hp = [scr(xy(p)) for p in (h_.get("pts") or []) if p]
            if len(hp) > 1:
                pygame.draw.lines(Z, BIO_HECHA_L, False, hp, 1)
            for j, (x, y) in enumerate(hp):
                pygame.draw.circle(Z, BIO_HECHA, (x, y), 7)
                put(Z, F["tiny"], str(j + 1), (x, y), BLACK, anchor="center")
            if hp:
                nm = (h_.get("sp") or "").split()
                put(Z, F["tiny"], "OK " + (nm[-1] if nm else "").upper(), (hp[-1][0] + 11, hp[-1][1] + 2), BIO_HECHA)
    pts = [p for p in (b.get("pts") or []) if p]
    step_ = b.get("step") or 0
    lejos = True
    dists = []
    for i, p in enumerate(pts if step_ < 3 else []):
        dm = hav(p, (lat, lon), R)
        dists.append(dm)
        dentro = dm < rng
        lejos = lejos and not dentro
        x, y = scr(xy(p))
        pygame.draw.circle(Z, (150, 40, 30) if dentro else (40, 110, 50), (x, y), max(4, int(rng * sc)), 2)
        pygame.draw.circle(Z, PURPLE, (x, y), 9)
        put(Z, F["tiny"], f"MUESTRA {i + 1}", (x + 14, y - 12), PURPLE)
    ship = ship_pos(b)
    if ship:
        x, y = scr(xy(ship))
        pygame.draw.polygon(Z, GREEN, [(x, y - 14), (x + 12, y + 10), (x - 12, y + 10)], 2)
        put(Z, F["tiny"], "NAVE", (x + 16, y - 8), GREEN)
    hdg = math.radians(b.get("hdg") or 0)
    def rot(a_, rr):
        return (cx + rr * math.sin(hdg + a_), cy - rr * math.cos(hdg + a_))
    pygame.draw.polygon(Z, AMBAR, [rot(0, 22), rot(2.5, 14), rot(math.pi, 4), rot(-2.5, 14)])
    ok = bool(pts) and lejos and step_ < 3
    pygame.draw.circle(Z, GREEN if ok or not pts else RED, (cx, cy), 30, 3)
    Z.set_clip(old)
    pygame.draw.rect(Z, DIM, r, 1)
    put(Z, F["tiny"], f"círculo = {rng} m (mínimo del género)  ·  toca para el zoom", (r.x + 8, r.y + 6), DIM, r.w - 60)
    nx = r.right - 16
    pygame.draw.line(Z, WHITE, (nx, r.y + 30), (nx, r.y + 12), 2)
    pygame.draw.polygon(Z, WHITE, [(nx, r.y + 6), (nx - 5, r.y + 14), (nx + 5, r.y + 14)])
    put(Z, F["tiny"], "N", (nx - 10, r.y + 8), WHITE, anchor="topright")
    if ship:
        put(Z, F["tiny"], f"nave a {fmt_m(round(hav((lat, lon), ship, R)))}", (r.x + 8, r.bottom - F["tiny"].get_height() - 6), GREEN)
    lz_hit(r, "biozoom")
    rb = pygame.Rect(r.right - 190, r.bottom - 54, 182, 46)
    pygame.draw.rect(Z, GREEN, rb, border_radius=8)
    put(Z, F["small"], "NAVE AQUÍ", rb.center, BLACK, anchor="center")
    lz_hit(rb, "naveaqui")

EV_LIST.append(("biohechas", "MAPA EXOBIO: MUESTRAS TERMINADAS"))

CHANGES.append(("2.6b", "MAPA de EXOBIOLOGÍA: las especies terminadas quedan marcadas con sus 3 muestras hasta dejar el planeta; sender v1.0b25"))
SENDER_OK = SENDER_REQ = "v1.0b25"
PANEL_VER = "v2.6b · 08/12/2026 10:00"
