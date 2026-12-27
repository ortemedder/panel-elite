# Panel Elite v2.4 · parte 67: v2.4b3 — QUEDA EN EL ASTEROIDE con antigüedad y estimación
#   El juego solo dice cuánto queda de la roca (Remaining) cuando le llega un prospector: no hay evento por fragmento.
#   - EDAD DEL DATO bajo la barra: «dato 79 % · hace 45 s» (naranja a partir de 1 min).
#   - ESTIMADO (~): con 2 lecturas de la MISMA roca (separadas 30 s o más) saca el ritmo (%/min, máx. 40) y
#     sigue bajando la barra hasta 0. Deja de bajar 5 min después del último dato. Se apaga en
#     AJUSTES > ALERTAS «MINERÍA: % ESTIMADO» (CPU: una resta por fotograma de la zona).
#   - AGOTADO (rojo) también con valores negativos (el juego da -0,65 %) y en ÚLTIMOS ASTEROIDES.

EV_LIST.append(("minaest", "MINERÍA: % ESTIMADO DEL ASTEROIDE"))

ROCA = {"sig": None, "lect": {}}          # firma de la roca -> [(hora, restante), ...]
EST_MAX = 300                              # segundos que se extrapola después del último dato
EST_GAP = 30                               # separación mínima entre las 2 lecturas (más juntas engañan: 100 -> 77 en 13 s)
EST_RMAX = 40                              # ritmo máximo creíble, %/min (el log del 04/12 dio unos 26 %/min)

def _roca_firma(last):
    return (str(last.get("content")), str(last.get("motherlode")),
            tuple((n, round(p, 2)) for n, p in (last.get("mats") or [])))

def roca_update(d, now):
    last = ((d or {}).get("mining") or {}).get("last")
    if not last or last.get("remaining") is None:
        return
    sig = str(last)[:300]
    if sig == ROCA["sig"]:
        return
    primera = ROCA["sig"] is None
    ROCA["sig"] = sig
    if primera:                            # el primer paquete tras arrancar: no sabemos cuándo se prospectó
        return
    f = _roca_firma(last)
    ROCA["lect"].setdefault(f, []).append((now, float(last["remaining"])))
    del ROCA["lect"][f][:-4]
    if len(ROCA["lect"]) > 12:
        ROCA["lect"].pop(next(iter(ROCA["lect"])))

def _est_on():
    return (cfg.get("ev") or {}).get("minaest", True)

def roca_estado(last, now):
    """(restante del juego, edad del dato en s o None, estimado o None, ritmo %/min o None)."""
    rem = float(last.get("remaining"))
    lec = ROCA["lect"].get(_roca_firma(last)) or []
    age = now - lec[-1][0] if lec else None
    if not _est_on() or len(lec) < 2 or rem <= 0:
        return rem, age, None, None
    (t0, r0), (t1, r1) = lec[-2], lec[-1]
    if r1 >= r0 or t1 - t0 < EST_GAP:
        return rem, age, None, None
    ritmo = min((r0 - r1) / (t1 - t0), EST_RMAX / 60)    # % por segundo
    est = max(0.0, r1 - ritmo * min(now - t1, EST_MAX))
    return rem, age, est, ritmo * 60

_mh_update_v24b3 = mh_update

def mh_update(d, now):
    try:
        roca_update(d, now)
    except Exception as ex:
        plog(f"roca: {ex}")
    return _mh_update_v24b3(d, now)

def m2_asteroide(Z, d, flags, now):
    m = (d or {}).get("mining") or {}
    last = m.get("last")
    ast = MH["ast"]
    age = now - ast[0][0] if ast else None
    a = c2_marco(Z, "ASTEROIDE PROSPECTADO", f"hace {age:.0f} s" if age is not None and age >= 3 else None)
    x, w = a.x, a.w
    y = a.y - 4
    ab = a.bottom                                          # v2.13: abajo, los hotspots del anillo donde estás
    if hs_aqui(d) and opt_on("hotspots"):
        ab -= 2 * (F["small"].get_height() + 4) + 8
        pygame.draw.line(Z, DIM, (x, ab), (x + w, ab), 1)
        hs_linea(Z, x, ab + 8, w, d, 2)
    if not last:
        put(Z, F["big"], "LANZA UN PROSPECTOR", (Z.get_width() // 2, a.y + 120), DIM, w, anchor="center")
        return
    cont = _cont(last.get("content"))
    if cont:
        cw_ = max(120, tw_(F["small"], cont) + 24)
        c2_etiqueta(Z, pygame.Rect(x + w - cw_, y, cw_, 42), cont, _ccol(cont))
    else:
        cw_ = 0
    if last.get("motherlode"):
        blink = int(now * 2) % 2 == 0
        r = pygame.Rect(x, y, 210, 42)
        pygame.draw.rect(Z, PURPLE if blink else BLACK, r, border_radius=6)
        pygame.draw.rect(Z, PURPLE, r, 3, border_radius=6)
        put(Z, F["small"], "VETA MADRE", r.center, BLACK if blink else PURPLE, anchor="center")
        put(Z, F["btn"], last["motherlode"].upper(), (x + 224, y + 2), PURPLE, w - 224 - cw_ - 12)
    y += 56
    hs = F["small"].get_height()
    for name, pct in (last.get("mats") or [])[:5]:
        put(Z, F["small"], name, (x, y), WHITE, w * 0.32)
        bx = pygame.Rect(x + int(w * 0.34), y + 4, int(w * 0.46), hs - 6)
        pygame.draw.rect(Z, DIM, bx, 2)
        pygame.draw.rect(Z, AMBAR if pct >= 20 else ORANGE, (bx.x + 3, bx.y + 3, int((bx.w - 6) * min(pct, 50) / 50), bx.h - 6))
        put(Z, F["small"], f"{pct:.1f} %".replace(".", ","), (x + w, y), AMBAR if pct >= 20 else WHITE, anchor="topright")
        y += hs + 10
    if last.get("remaining") is not None:
        rem, edad, est, ritmo = roca_estado(last, now)
        if est is not None:
            val = est
            txt = "~ AGOTADO" if est <= 0 else f"~{est:.0f} % ESTIMADO"
            col = RED if est <= 0 else AMBAR
        else:
            val = rem
            txt = "AGOTADO" if rem <= 0 else f"{rem:.0f} %"
            col = GREEN if rem >= 100 else ORANGE if rem > 0 else RED
        y = c2_barra(Z, x, y + 4, w, 28, "QUEDA EN EL ASTEROIDE", val, col, txt=txt) + 4
        if edad is not None:
            nota = f"dato {max(rem, 0):.0f} % · hace {fdur_s(edad)}"
            if ritmo:
                nota += f" · {ritmo:.1f} %/min".replace(".", ",")
            put(Z, F["tiny"], nota, (x, y), ORANGE if edad >= 60 else DIM, w)
            y += F["tiny"].get_height() + 2
        y += 6
    if len(ast) > 1 and y < ab - 40:
        pygame.draw.line(Z, DIM, (x, y), (x + w, y), 1)
        y += 6
        put(Z, F["tiny"], "ÚLTIMOS ASTEROIDES", (x, y), DIM)
        y += F["tiny"].get_height() + 4
        for t_, mat, pct, c, ml, rm in ast[1:]:
            if y + hs > ab + 6:
                break
            put(Z, F["tiny"], time.strftime("%H:%M", time.localtime(t_)), (x, y + 3), DIM)
            put(Z, F["small"], f"{mat} {pct:.0f} %", (x + 90, y), WHITE, w * 0.5)
            est_ = "VETA" if ml else ("AGOTADO" if rm is not None and rm <= 0 else c)
            put(Z, F["small"], est_, (x + w, y), PURPLE if ml else RED if est_ == "AGOTADO" else _ccol(c),
                anchor="topright")
            y += hs + 4

def fdur_s(s):
    s = int(s)
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60:02d} s"

CHANGES.append(("2.4b3", "MINERÍA: lo que queda del asteroide con la edad del dato, % ESTIMADO (~) con 2 lecturas de la misma roca (AJUSTES > ALERTAS) y AGOTADO con valores negativos"))
PANEL_VER = "v2.4b3 · 04/12/2026 10:30"
