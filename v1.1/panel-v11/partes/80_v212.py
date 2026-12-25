# Panel v2.12 «AUTOSALTO: motivo, llegada y tiempos» (parte 80) · va con el sender v1.0b28 (autosalto v2.0 beta 155)
#   1) POR QUÉ SE HA PARADO: al acabar, EN VUELO (en la barra DELANTE) y VIAJE (en el cartel) dicen el motivo: rojo si es
#      un problema, gris si lo has parado tú, verde si ha llegado. Hasta la v2.11b un problema salía como «TERMINADO». El
#      motivo lo manda el sender (autosalto_fin.json); si no llega, se saca del REGISTRO.
#      Aviso con voz (y al robot) si se para por un problema o si espera a que traces la ruta a mano.
#   2) LO QUE FALTA DE TODA LA RUTA: saltos y hora de llegada al destino final (antes, solo lo del tramo). Con el
#      autosalto parado, el tiempo que queda. El tiempo es aproximado (~): con sus 1.020 saltos falla un 11 % de media.
#   3) ANILLO VERDE: donde va a repostar de verdad. El autosalto bajó su límite del 40 al 30 %; ahora se usa el suyo.
#   4) TIEMPO POR FASE (en VIAJE, encima de INICIAR): en qué se va cada salto, de este viaje o de toda la ruta.
# ALERTAS > AUTOSALTO: AVISO SI SE PARA · MOTIVO Y LLEGADA · TIEMPO POR FASE. Sin CPU extra: usa los paquetes que ya
# llegan (1 por segundo). Los tiempos de la ruta se guardan en as_fases.json cada 5 minutos como mucho.
# Además (partes 69, 77 y 78): las fases largas ya no tapan sus segundos, al parar no queda un PROCESO encendido y las
# estrellas AeBe y MS no salen como repostables (igual que en el autosalto).

EV_LIST.append(("asparada", "AUTOSALTO: AVISO SI SE PARA"))
EV_LIST.append(("asmotivo", "AUTOSALTO: MOTIVO Y LLEGADA"))
EV_LIST.append(("asfases", "AUTOSALTO: TIEMPO POR FASE"))
SENDER_OK = SENDER_REQ = "v1.0b28"
A11_SIN = "sin datos del lanzador: hace falta el sender v1.0b28 en el PC"
AS28_SIN_MEDIA = AS28_SIN_MEDIA + ("esperando ruta a mano", "juego cerrado", "error")
A12 = {"par": 0, "fin": 0.0, "espera": 0.0, "ult": 0.0, "largo": False, "spansh": False}
A12_COL = {"problema": (198, 40, 40), "parado": (66, 66, 66), "destino": (46, 125, 50)}

def a12_av():
    return (state["data"] or {}).get("asviaje") or {}

# ---------------------------------------------------------------------------------------------------------------
# 1) Por qué se ha parado
# ---------------------------------------------------------------------------------------------------------------
def a12_mot_log():
    """El motivo según el REGISTRO (sender sin la carpeta del autosalto, o autosalto anterior a la beta 150)."""
    for l in reversed(list(AS["log"])[-10:]):
        t = l[9:].strip()
        if "Paro" in t and not t.startswith(("Fin:", "[")):
            return t.replace(" Paro.", "").rstrip(". ")
    return ""

_as_estado_v211b = as_estado

def a12_fin(now):
    """Cómo acabó: {tipo: problema | parado | destino, mot, sis, t}. None si está en marcha o no se sabe."""
    if not a10_on("asmotivo") or _as_estado_v211b(now)[2]:
        return None
    p, st = a12_av().get("par"), AS["st"] or {}
    if p and p.get("tipo") in A12_COL:
        return p
    if not st.get("fin"):
        return None                              # nunca ha llegado nada, o se ha cortado la señal
    f = (st.get("fase") or "").lower()
    tipo = {"destino alcanzado": "destino", "parado": "parado"}.get(f, "problema")
    mot = a12_mot_log() if tipo == "problema" else ""
    if tipo == "problema" and not mot:
        if f == "terminado":
            return None                          # no se sabe por qué: se queda TERMINADO, como siempre
        mot = "error del programa" if f == "error" else st.get("fase") or "?"
    return {"tipo": tipo, "mot": mot, "sis": "", "t": AS["t"]}

def as_estado(now):
    """(texto, color, activo). Parado por un problema, en rojo; en el destino, en verde."""
    r = _as_estado_v211b(now)
    f = None if r[2] else a12_fin(now)
    if not f:
        return r
    return {"problema": ("PARADO", RED, False), "parado": ("PARADO", ORANGE, False),
            "destino": ("EN DESTINO", GREEN, False)}[f["tipo"]]

def a12_txt(f):
    m = (f.get("mot") or "").strip()
    if f["tipo"] == "problema":
        return "PROBLEMA: " + (m[:1].upper() + m[1:] if m else "mira el registro")
    return "PARADO POR TI" if f["tipo"] == "parado" else "DESTINO ALCANZADO"

def a12_cuando(f, now):
    t = f.get("t")
    if not t:
        return ""
    lt, hoy = time.localtime(t), time.localtime(now)
    h = time.strftime("%H:%M", lt)
    return f"a las {h}" if lt[:3] == hoy[:3] else f"el {lt.tm_mday}/{lt.tm_mon} a las {h}"

def a12_donde(f, now):
    return a12_cuando(f, now) + (f" en {f['sis']}" if f.get("sis") else "")

def a12_cartel(L, r, f, dch, grande=True):
    """Barra de color con el motivo. Si es largo, letra más pequeña y, si hace falta, dos líneas."""
    r = pygame.Rect(r)
    pygame.draw.rect(L, A12_COL[f["tipo"]], r, border_radius=6)
    wd = 0
    if dch:
        wd = put(L, F["small"], dch, (r.right - 14, r.centery), WHITE, r.w // 2 - 20, anchor="midright") + 24
    w, txt = r.w - 28 - wd, a12_txt(f)
    for k in (("btn", "small") if grande else ("small",)):
        if tw_(F[k], txt) <= w:
            put(L, F[k], txt, (r.x + 14, r.centery), WHITE, anchor="midleft")
            return
    ln, h = wrap_lines(F["tiny"], txt, w), F["tiny"].get_height()
    if len(ln) > 2:
        ln = [ln[0], " ".join(ln[1:])]
    y = r.centery - h * len(ln) // 2
    for i, l in enumerate(ln):
        put(L, F["tiny"], l, (r.x + 14, y + i * h), WHITE, w)

_a10_delante_v211b = a10_delante

def a10_delante(L, x0, x1, y, h, st, now):
    f = a12_fin(now)
    if f:
        return a12_cartel(L, (x0, y, x1 - x0, h), f, a12_donde(f, now))
    if a10_on("asmotivo") and (st.get("fase") or "") == "Esperando ruta a mano" and as_estado(now)[2]:
        r = pygame.Rect(x0, y, x1 - x0, h)
        pygame.draw.rect(L, A10_NAR if int(now * 2) % 2 else (150, 70, 0), r, border_radius=6)
        put(L, F["btn"], "TRAZA LA RUTA A MANO EN EL MAPA", (x0 + 14, r.centery), WHITE, 640, anchor="midleft")
        put(L, F["small"], "sigue solo en cuanto la vea", (x1 - 14, r.centery), WHITE, anchor="midright")
        return
    return _a10_delante_v211b(L, x0, x1, y, h, st, now)

_a11_cartel_v211b = a11_cartel

def a11_cartel(L, r, av, modo):
    now = time.time()
    f = a12_fin(now)
    if not f or (modo == "toda" and f["tipo"] != "problema") or (f["tipo"] == "destino" and (av or {}).get("fin")):
        return _a11_cartel_v211b(L, r, av, modo)
    return a12_cartel(L, r, f, a12_donde(f, now), grande=False)

# --- aviso con voz (y al robot) ---
def a12_avisa(titulo, big, lines, col=RED):
    plog(f"{titulo}: {big}")
    if not ev_on("asparada"):
        return
    corto = None
    if len(big) > 40:                            # un motivo largo se ve en dos partes, pero la voz lo dice seguido
        corto = big[:41].rsplit(" ", 1)[0]
        lines = [(big[len(corto):].strip(), WHITE)] + lines
    _xa_show("asparada", col=col, title=titulo, big=big, corto=corto, lines=lines, secs=10)

def a12_paquete(d):
    """Con cada paquete del sender: ¿ha llegado una parada nueva?"""
    now, d = time.time(), d or {}
    p = (d.get("asviaje") or {}).get("par")
    t = p.get("t") if p else None
    if "asviaje" in d and t != A12["par"]:
        primera, A12["par"] = A12["par"] == 0, t             # la que ya estaba al encender el panel no se avisa
        if p and not primera and abs((d.get("pcnow") or now) - (t or 0)) < 120:
            A12["fin"] = 0.0
            if p.get("tipo") == "problema":
                m = p.get("mot") or "mira el registro"
                if now - A12["ult"] > 60:        # si no, es la misma que ya se ha avisado por el REGISTRO
                    a12_avisa("AUTOSALTO PARADO", m[:1].upper() + m[1:], [f"en {p['sis']}"] if p.get("sis") else [])
            else:
                plog(f"AUTOSALTO: {a12_txt(p)}")
    if A12["fin"] and now - A12["fin"] > 8:      # ha acabado y el sender no dice por qué: lo que diga el REGISTRO
        A12["fin"] = 0.0
        f = a12_fin(now)
        if f and f["tipo"] == "problema":
            A12["ult"] = now
            a12_avisa("AUTOSALTO PARADO", f["mot"][:1].upper() + f["mot"][1:], [])

_mkt_recuenta_v212 = mkt_recuenta

def mkt_recuenta(d):
    try:
        a12_paquete(d)
    except Exception as ex:
        log_exc("aviso autosalto", ex)
    return _mkt_recuenta_v212(d)

# ---------------------------------------------------------------------------------------------------------------
# 2) Lo que falta de toda la ruta
# ---------------------------------------------------------------------------------------------------------------
def a12_dur(s):
    """Redondeado: el cálculo falla un 11 % de media."""
    m = s / 60.0
    p = 1 if m < 20 else 5 if m < 120 else 10
    m = max(1, int(round(m / p)) * p)
    return f"{m} min" if m < 90 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")

def a12_llegada(ru, now):
    """(saltos que faltan, «llegas ~21:05» o «unos 40 min»). None si el sender no lo manda o ya no falta nada."""
    fa = (ru or {}).get("falta")
    if not a10_on("asmotivo") or not fa or not fa.get("n"):
        return None
    s, st = fa.get("s") or 0, AS["st"] or {}
    if not as_estado(now)[2] or st.get("pausa"):
        return fa["n"], "~" + a12_dur(s)
    desde = min(now, fa.get("l") or a12_av().get("t") or now)    # cuándo se llegó a este sistema
    t = max(desde + s, now + s - (fa.get("u") or 0))             # si este salto se alarga, la llegada se retrasa
    if s > 1200:
        t = round(t / 300.0) * 300
    lt, h = time.localtime(t), time.strftime("~%H:%M", time.localtime(t))
    if t - now > 86400:
        return fa["n"], f"llegas el {lt.tm_mday}/{lt.tm_mon}"
    return fa["n"], ("llegas " if lt.tm_yday == time.localtime(now).tm_yday else "mañana ") + h

_a11_ruta_txt_v211b = a11_ruta_txt

def a11_ruta_txt(ru):
    f = a12_llegada(ru, time.time())
    if not f:
        return _a11_ruta_txt_v211b(ru)
    if not A12["largo"]:
        return f"faltan {f[0]} · {f[1]}"
    sp = ru.get("src") == "Spansh"               # en la ruta de Spansh cada casilla es un punto, con uno o más saltos
    return f"{ru.get('h') or 0} de {ru.get('n') or 0} {'puntos' if sp else 'saltos'} · faltan {f[0]}{' saltos' if sp else ''} · {f[1]}"

_a11_ruta_grande_v211b = a11_ruta_grande

def a11_ruta_grande(L, r, av):                   # en VIAJE cabe entero
    A12["largo"] = True
    try:
        return _a11_ruta_grande_v211b(L, r, av)
    finally:
        A12["largo"] = False

_a10_ruta_v211b = a10_ruta
_a10_caja_v211b = a10_caja

def a10_caja(L, r, titulo, dch=None, col=None):
    if titulo == "RUTA" and dch and A12["spansh"]:
        dch = "este tramo: " + dch               # con Spansh, el juego solo sabe hasta el punto siguiente
    return _a10_caja_v211b(L, r, titulo, dch, col)

def a10_ruta(L, r, d, st, now):
    ru = ((d or {}).get("asviaje") or {}).get("ruta") or {}
    A12["spansh"] = a10_on("asmotivo") and ru.get("src") == "Spansh"
    try:
        return _a10_ruta_v211b(L, r, d, st, now)
    finally:
        A12["spansh"] = False

# ---------------------------------------------------------------------------------------------------------------
# 3) Anillo verde: el límite de repostaje del propio autosalto (30 % si el sender no lo sabe)
# ---------------------------------------------------------------------------------------------------------------
_as28_prevision_v211b = as28_prevision

def as28_prevision(st, nodes):
    global AS28_REPOSTAR_SI
    rep = (a12_av().get("cfg") or {}).get("rep")
    if rep == 0 and st.get("proc") != 2:
        return None                              # con «Repostar en la ruta» quitado
    AS28_REPOSTAR_SI = (rep or 30) / 100.0
    return _as28_prevision_v211b(st, nodes)

# ---------------------------------------------------------------------------------------------------------------
# 4) Tiempo por fase
# ---------------------------------------------------------------------------------------------------------------
A12_FILE = os.path.join(PANEL_DIR, "as_fases.json")
A12_GR = (("proceso 5", "En la N"), ("alineando", "Alinear"), ("saltando", "Saltar"), ("apartando", "Apartarse"),
          ("proceso 3", "Escapar"), ("huyendo", "Escapar"), ("parada de emergencia", "Escapar"), ("proceso 4", "Enana"),
          ("repostando", "Repostar"), ("buscando", "Repostar"), ("trazando desvio", "Repostar"),
          ("trazando ruta", "Trazar ruta"), ("volviendo", "Trazar ruta"), ("revisando", "Reparar"), ("reparando", "Reparar"))
A12F = {"t": 0.0, "sal": None, "seg": 0, "viaje": {}, "nv": 0, "rid": None, "ruta": {}, "nr": 0, "tg": 0.0}

def a12_grupo(fase):
    f = (fase or "").lower()
    return next((g for k, g in A12_GR if f.startswith(k)), None)     # pausas, esperas y paradas no cuentan

def a12_lee():
    if A12F["rid"] is None:
        A12F["rid"] = ""
        try:
            with open(A12_FILE, encoding="utf-8") as fh:
                j = json.load(fh)
            A12F.update(rid=str(j["rid"]), ruta={str(k): float(v) for k, v in j["ruta"].items()}, nr=int(j["nr"]))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass

def a12_guarda(now):
    A12F["tg"] = now
    try:
        with open(A12_FILE + ".tmp", "w", encoding="utf-8") as fh:
            json.dump({"rid": A12F["rid"], "nr": A12F["nr"], "ruta": {k: round(v, 1) for k, v in A12F["ruta"].items()}}, fh)
        os.replace(A12_FILE + ".tmp", A12_FILE)
    except OSError as e:
        plog("as_fases.json:", e)

def a12_fases_suma(st, now):
    """Un paquete por segundo: el tiempo desde el anterior se apunta a la fase en la que está."""
    a12_lee()
    n, seg, dt = st.get("saltos") or 0, st.get("seg") or 0, now - A12F["t"]
    A12F["t"] = now
    if A12F["sal"] is None or n < A12F["sal"] or seg < A12F["seg"]:      # panel recién encendido o viaje nuevo
        A12F.update(viaje={}, nv=0)
        mas = 0
    else:
        mas = n - A12F["sal"]
    A12F["sal"], A12F["seg"] = n, seg
    rid = a12_av().get("rid") or ""
    A12F["nv"] += mas
    A12F["nr"] += mas
    if rid and rid != A12F["rid"]:               # ruta nueva (se sabe tras su primer salto): empieza con lo de este viaje
        if A12F["rid"]:
            pronto = A12F["nv"] <= 1
            A12F.update(ruta=dict(A12F["viaje"]) if pronto else {}, nr=A12F["nv"] if pronto else 0)
        A12F["rid"] = rid
    g = None if st.get("fin") or st.get("pausa") else a12_grupo(st.get("fase"))
    if g and 0 < dt < 5:
        for k in ("viaje", "ruta"):
            A12F[k][g] = A12F[k].get(g, 0.0) + dt
    if (mas and now - A12F["tg"] > 300) or (st.get("fin") and A12F["nr"]):
        a12_guarda(now)

_as_medir_v211b = _as_medir

def _as_medir(st):
    fin0 = (AS.get("st0") or {}).get("fin")
    AS["st0"] = st
    _as_medir_v211b(st)
    now = time.time()
    a12_fases_suma(st, now)
    if not st.get("fin"):
        A12["ult"] = 0.0
    elif fin0 is False:
        A12["fin"] = now                         # acaba de terminar: el motivo llega ahora con el sender
    if not st.get("fin") and (st.get("fase") or "") == "Esperando ruta a mano":
        if now - A12["espera"] > 180:            # al empezar a esperar y cada 3 minutos
            A12["espera"] = now
            a12_avisa("EL AUTOSALTO TE ESPERA", "TRAZA LA RUTA A MANO", ["el juego no puede trazarla solo",
                                                                          "sigue él en cuanto la vea"], ORANGE)
    else:
        A12["espera"] = 0.0

def a12_fases(L, r, modo):
    fs, n = (A12F["ruta"], A12F["nr"]) if modo == "toda" else (A12F["viaje"], A12F["nv"])
    a10_caja(L, r, "TIEMPO POR FASE")
    hs, tot = F["small"].get_height(), sum(fs.values())
    x0, x1, y = r.x + 14, r.right - 14, r.y + 12
    if not n or tot <= 0:
        for i, l in enumerate(wrap_lines(F["tiny"], "se llena con el autosalto en marcha, desde el primer salto", r.w - 28)):
            put(L, F["tiny"], l, (x0, y + 4 + i * F["tiny"].get_height()), DIM)
        return
    filas = sorted(fs.items(), key=lambda kv: -kv[1])[:max(1, (r.bottom - 4 - y) // hs)]
    for i, (g, s) in enumerate(filas):
        yy = y + i * hs
        put(L, F["small"], g, (x0, yy), YELLOW if i == 0 else WHITE, r.w - 150)
        put(L, F["tiny"], f"{100 * s / tot:.0f} %", (x1 - 62, yy + hs - F["tiny"].get_height() - 1), DIM, anchor="topright")
        put(L, F["small"], a10_mmss(s / n), (x1, yy), YELLOW if i == 0 else WHITE, anchor="topright")

_a11_lista_v211b = a11_lista

def a11_lista(L, r, av, modo, st):
    _a11_lista_v211b(L, r, av, modo, st)
    if a10_on("asfases"):                        # el hueco de encima de INICIAR
        yb = r.bottom + 4 - 3 * (F["btn"].get_height() + 18) - 16
        a12_fases(L, pygame.Rect(r.right + 12, r.y, 270, yb - 12 - r.y), modo)

CHANGES.append(("2.12", "AUTOSALTO: dice POR QUÉ SE HA PARADO (rojo si es un problema, con aviso de voz) y avisa si espera la ruta a mano; saltos y hora de llegada de TODA LA RUTA; el anillo verde del repostaje usa el límite del autosalto (30 %); TIEMPO POR FASE en VIAJE; sender v1.0b28: busca solo la carpeta del autosalto, le pone la IP de la Pi e INICIAR usa las casillas del lanzador (autosalto beta 156)"))
PANEL_VER = "v2.12 · 25/12/2026 09:04"
