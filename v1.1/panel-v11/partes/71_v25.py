# Panel Elite v2.5 · parte 71
#   - CONSTRUCCIÓN TERMINADA ya no sale en cada reinicio: el panel no toma la foto de partida hasta que llega la
#     colonia del sender (antes la tomaba del primer paquete, que tras reiniciar no la trae) y guarda las ya avisadas
#     en colfin_vistos.json. La primera vez (sin fichero) no avisa de las que ya estaban terminadas.
#   - ESCUDOS: sin reloj mm:ss (cambiado en sus partes). En el REGISTRO de combate (nave y a pie) salen las líneas
#     ESCUDOS CAÍDOS (rojo) y ESCUDOS ARRIBA · recuperados a los N s, mezcladas por hora con los derribos.
#   - MAPA a pie: la batería es una PILA y los explosivos (granada G, EMP E, escudo P) una CAJA con sus letras; los
#     cogidos a menos de 5 m se juntan en la misma caja. Se apaga en ALERTAS > «MAPA A PIE: PILA Y CAJAS».
#   - NÚCLEO al fijar nave: encendido de fábrica (parte 54).

# ---------------------------------------------------------------------------------------------------------------
# CONSTRUCCIÓN TERMINADA
# ---------------------------------------------------------------------------------------------------------------
COLFIN_FILE = os.path.join(PANEL_DIR, "colfin_vistos.json")

def colfin_cargar():
    try:
        with open(COLFIN_FILE, encoding="utf-8") as fh:
            return set(str(x) for x in json.load(fh))
    except (OSError, ValueError, TypeError):
        return None

def colfin_guardar(vistos):
    try:
        tmp = COLFIN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(sorted(vistos)[-200:], fh)
        os.replace(tmp, COLFIN_FILE)
    except OSError as e:
        log_exc("colfin_vistos", e)

SXW["colv"] = colfin_cargar()                     # None = primera vez (sin fichero)

def sounds_watch(now):
    with lock:
        d, rx = state["data"], state["rx"]
    if not d or now - rx > 5:
        return
    h_ = (d.get("pax") or {}).get("hoy") or {}
    n_, cr_ = h_.get("n") or 0, h_.get("cr") or 0
    if SXW["pax"] is not None and h_.get("day") == SXW["pax"][2] and n_ > SXW["pax"][0]:
        _xa_show("paxentrega", col=GREEN, title="PASAJEROS ENTREGADOS", big=f"+{n_ - SXW['pax'][0]} PASAJEROS",
                 lines=[f"+{cr(cr_ - SXW['pax'][1])} cr · hoy {n_} pasajeros"], secs=6)
    SXW["pax"] = (n_, cr_, h_.get("day"))
    col = d.get("colonia")
    if not isinstance(col, dict) or "list" not in col:      # aún no ha llegado la colonia: no se toma la foto
        return
    done = {str(x.get("mid")): (x.get("st") or x.get("sys") or "") for x in (col.get("list") or []) if x.get("done")}
    if SXW["colv"] is None:                                 # primera vez: las ya terminadas no avisan
        SXW["colv"] = set(done)
        colfin_guardar(SXW["colv"])
        return
    nuevas = [mid for mid in done if mid not in SXW["colv"]]
    for mid in nuevas:
        _xa_show("colfin", col=GREEN, title="¡CONSTRUCCIÓN TERMINADA!", big=done[mid].upper()[:30],
                 lines=["enhorabuena, comandante"], secs=10)
    if nuevas:
        SXW["colv"].update(nuevas)
        colfin_guardar(SXW["colv"])

# ---------------------------------------------------------------------------------------------------------------
# ESCUDOS en el REGISTRO de combate
# ---------------------------------------------------------------------------------------------------------------
SHL = {"sd": None, "ev": deque(maxlen=8)}
SHL_VIDA = 15 * 60                                  # las líneas de escudos se quitan del registro a los 15 min

def escudos_watch(now):
    with lock:
        d = state["data"] or {}
    flags = d.get("Flags", 0)
    sd = None if flags & 8 else (d.get("combat") or {}).get("sd")
    if sd and sd != SHL["sd"]:
        SHL["ev"].append(("down", sd, 0))
    elif not sd and SHL["sd"] and flags & 8:
        SHL["ev"].append(("up", now, max(0, int(now - SHL["sd"]))))
    SHL["sd"] = sd

_render_v25 = render

def render(surf):
    r_ = _render_v25(surf)
    try:
        escudos_watch(time.time())
    except Exception as e:
        log_exc("escudos registro", e)
    return r_

def _seg_txt(s):
    return f"{s} s" if s < 60 else f"{s // 60} min {s % 60:02d} s"

def _reg_kills(Z, d, a, palabra):
    now = time.time()
    kills = ((d.get("combat") or {}).get("kills") or [])[:3]
    filas = []
    for i, k_ in enumerate(kills):                           # los derribos sin hora van detrás, en su orden
        t_ = k_[3] if len(k_) > 3 and k_[3] else None
        filas.append((t_ if t_ else -i, "kill", k_))
    for tipo, t_, s in SHL["ev"]:
        if now - t_ < SHL_VIDA:
            filas.append((t_, tipo, s))
    filas = sorted(filas, key=lambda f: -f[0])[:3]
    x, w = a.x, a.w
    y = a.y - 12
    lh = (a.bottom + 8 - y) // 3
    if not filas:
        put(Z, F["small"], f"sin {palabra.lower()}s en esta sesión", (x, y + 4), DIM)
    for t_, tipo, k_ in filas:
        if t_ and t_ > 0:
            put(Z, F["tiny"], time.strftime("%H:%M", time.localtime(t_)), (x, y + 3), DIM)
        if tipo == "down":
            put(Z, F["small"], "ESCUDOS CAÍDOS", (x + 90, y), RED)
        elif tipo == "up":
            put(Z, F["small"], "ESCUDOS ARRIBA", (x + 90, y), BLUE)
            put(Z, F["small"], f"recuperados a los {_seg_txt(k_)}", (x + w, y), BLUE, anchor="topright")
        else:
            tgt, rew, kind = k_[0], k_[1], k_[2]
            tag, sub, col = C2_TIPO.get(kind, (palabra, "", DIM))
            put(Z, F["small"], palabra.upper(), (x + 90, y), GREEN)
            put(Z, F["small"], tgt, (x + 250, y), WHITE, w * 0.4)
            put(Z, F["tiny"], sub, (x + 250 + int(w * 0.42), y + 3), col)
            if rew:
                put(Z, F["small"], f"+{fnum(rew, 0)} cr", (x + w, y), GREEN, anchor="topright")
        y += lh
    lz_hit((0, 0, Z.get_width(), Z.get_height()), "vista", 61)

# ---------------------------------------------------------------------------------------------------------------
# MAPA a pie: PILA y CAJAS
# ---------------------------------------------------------------------------------------------------------------
EV_LIST.append(("mapaiconos", "MAPA A PIE: PILA Y CAJAS"))
ITEM_KIND.update({"amm_grenade_frag": "gG", "amm_grenade_emp": "gE", "amm_grenade_shield": "gP"})
CAJA_JUNTA = 5.0                                    # metros: lo cogido más cerca va en la misma caja
CAJA_ORDEN = "GEP"

class _MapOn:
    def __getitem__(self, k):
        return ev_on("mapaiconos")

MAPI = _MapOn()

def map_cajas(marks):
    """Junta los explosivos cercanos en una sola marca ("caja", (x, y, letras))."""
    if not ev_on("mapaiconos"):
        return [("gren" if k.startswith("g") and k != "gren" else k, p) for k, p in marks]
    out, cajas = [], []
    for k, p in marks:
        if k == "gren" or (len(k) == 2 and k[0] == "g" and k[1] in CAJA_ORDEN):
            letra = k[1] if k != "gren" else ""
            for c in cajas:
                if math.hypot(c[0] - p[0], c[1] - p[1]) < CAJA_JUNTA:
                    c[2].add(letra)
                    break
            else:
                cajas.append([p[0], p[1], {letra}])
        else:
            out.append((k, p))
    for cx, cy, letras in cajas:
        out.append(("caja", (cx, cy, "".join(l for l in CAJA_ORDEN if l in letras))))
    return out

def draw_pila(surf, x, y):
    cuerpo = pygame.Rect(x - 5, y - 6, 10, 15)
    pygame.draw.rect(surf, YELLOW, (x - 2, y - 9, 4, 3))
    pygame.draw.rect(surf, YELLOW, cuerpo, 2)
    pygame.draw.rect(surf, YELLOW, (cuerpo.x + 3, cuerpo.y + 7, cuerpo.w - 6, cuerpo.h - 10))

def draw_caja(surf, x, y, letras):
    f = F["tiny"]
    tw = tw_(f, letras) if letras else 0
    r = pygame.Rect(0, 0, max(16, tw + 8), 13)
    r.center = (x, y)
    pygame.draw.rect(surf, BLACK, r)
    pygame.draw.rect(surf, GREY, r, 2)
    if letras:
        put(surf, f, letras, r.center, WHITE, anchor="center")

CHANGES.append(("2.5", "CONSTRUCCIÓN TERMINADA ya no se repite al reiniciar; ESCUDOS sin reloj y con CAÍDOS / ARRIBA (recuperados a los N s) en el REGISTRO; MAPA a pie con PILA y CAJAS G E P; NÚCLEO al fijar encendido de fábrica"))
PANEL_VER = "v2.5 · 06/12/2026 13:00"
