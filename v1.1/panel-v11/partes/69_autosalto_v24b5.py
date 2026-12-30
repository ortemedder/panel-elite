# Panel Elite v2.4 · parte 69: v2.4b5 — AUTOSALTO (mando a distancia del autosalto del PC)
#   El autosalto (repo autosalto-elite, v0.36 o más) corre en el PC: mira la pantalla del juego, pulsa las teclas y
#   salta la ruta. El panel solo lo manda y lo enseña:
#   - 3 NAVEGACIÓN > pestaña AUTOSALTO (230), pantalla entera en el MENÚ de la HDMI (y en la pequeña).
#   - INICIAR (dos toques, para no arrancarlo sin querer): el sender v1.0b23 abre «autosalto.py --panel» en el PC.
#   - PARAR (un toque): el sender se lo pasa al autosalto, que para igual que con FIN.
#   - ESTADO cada segundo (UDP 47805, «AS2 {json}»): salto N/M, destino y su estrella, fase, proceso, combustible
#     y temperatura. CONTADOR del viaje: saltos, años luz, tiempo, repostajes, y MEDIAS POR SALTO (tiempo, años luz,
#     toneladas). REGISTRO: las últimas líneas del autosalto («AS1 …», las mismas que la pantalla de 5").
#   Sin CPU extra: un hilo que escucha el puerto 47805 y una pantalla más.

AS_PORT = 47805
AS = {"st": None, "t": 0.0, "log": deque(maxlen=80), "sure": 0.0, "sent": 0.0}
# v2.4b5b: media de tiempo SIN REPOSTAR. Se mide con el reloj del viaje del autosalto («seg») entre dos subidas de
# «saltos»; si en ese tramo subió «repostajes», el salto no cuenta. Si el panel arranca a mitad de viaje, el primer
# tramo no se cuenta (no se sabe cuándo empezó).
AS_SR = {"n": None, "seg": 0, "rep": 0, "suma": 0.0, "cuenta": 0}

def _as_medir(st):
    n, seg, rep = st.get("saltos") or 0, st.get("seg") or 0, st.get("repostajes") or 0
    if AS_SR["n"] is None or n < AS_SR["n"] or seg < AS_SR["seg"]:      # panel recién arrancado o viaje nuevo
        AS_SR.update(n=n, seg=seg, rep=rep, suma=0.0, cuenta=0)
        return
    if n > AS_SR["n"]:
        if n == AS_SR["n"] + 1 and rep == AS_SR["rep"]:
            AS_SR["suma"] += seg - AS_SR["seg"]
            AS_SR["cuenta"] += 1
        AS_SR.update(n=n, seg=seg, rep=rep)

SENDER_OK = SENDER_REQ = "v1.0b23"
MENU[230] = "AUTOSALTO"
TABS[0].append((230, "AUTOSALTO"))
PARENT[230] = 0
AS_BTN = {"iniciar": pygame.Rect(8, H - 42, 150, 36), "parar": pygame.Rect(166, H - 42, 150, 36)}
AS_REPOST = "KGBFOAM"

def as_repostable(c):
    """¿Da combustible? Como el autosalto: las AeBe (Herbig) y las MS no; las gigantes («K_OrangeGiant») sí."""
    c = (c or "").split("_")[0]
    return len(c) == 1 and c in AS_REPOST

AS_PELIG = ("D", "N", "H", "Su")

def as_loop():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", AS_PORT))
    except OSError as e:
        plog("AUTOSALTO: no puedo escuchar el puerto", AS_PORT, e)
        return
    while True:
        try:
            pkt, _a = s.recvfrom(4096)
            txt = pkt.decode("utf-8", "ignore")
            if txt.startswith("AS2 "):
                st = json.loads(txt[4:])
                AS["st"], AS["t"] = st, time.time()
                _as_medir(st)
            elif txt.startswith("AS1 "):
                AS["log"].append(txt[4:].strip())
            else:
                continue
            if ui.get("view") == 230:
                TAP_EV.set()
        except Exception as e:
            log_exc("autosalto udp", e)

threading.Thread(target=as_loop, daemon=True, name="autosalto").start()

def as_estado(now):
    """(texto, color, activo) del autosalto."""
    st, age = AS["st"], now - AS["t"]
    if st is None:
        return "SIN AUTOSALTO", DIM, False
    if st.get("fin"):
        return (st.get("fase") or "TERMINADO").upper(), ORANGE, False
    if age > 5:
        return "SIN SEÑAL", RED, False
    return "EN MARCHA", GREEN, True

def as_orden(orden):
    pc = pc_addr()
    if not pc:
        set_alert("NO SÉ LA IP DEL PC", "el sender no está enviando", RED, 3)
        return
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.sendto(("ELITEPANEL-AUTOSALTO|" + orden).encode(), (pc, 5006))
        so.close()
        AS["sent"] = time.time()
        AS["log"].append(time.strftime("%H:%M:%S") + " [PANEL] " + orden)
    except OSError as e:
        set_alert("NO SE PUDO MANDAR", str(e)[:40], RED, 3)

def _as_mmss(seg):
    seg = int(seg or 0)
    return f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}" if seg >= 3600 else f"{seg // 60}:{seg % 60:02d}"

def _as_btn(surf, r, txt, col, filled, lit):
    if filled or lit:
        pygame.draw.rect(surf, WHITE if lit else col, r, border_radius=6)
        put(surf, F["btn"], txt, r.center, BLACK, r.w - 8, "center")
    else:
        pygame.draw.rect(surf, col, r, 2, border_radius=6)
        put(surf, F["btn"], txt, r.center, col, r.w - 8, "center")

def view_autosalto(surf, d, flags, now):
    st = AS["st"] or {}
    est, col, activo = as_estado(now)
    y = TOP + 2
    put(surf, F["small"], "AUTOSALTO", (8, y), DIM)
    bcol = col if not activo or int(now * 2) % 2 else WHITE
    put(surf, F["small"], est, (90, y), bcol, 230)
    if AS["st"] is not None:
        put(surf, F["tiny"], f"{st.get('v', '')} · hace {max(0, int(now - AS['t']))} s", (W - 8, y + 2), DIM, anchor="topright")
    # --- izquierda: salto, destino, fase, proceso ---
    x0, y0 = 8, TOP + 20
    put(surf, F["tiny"], "SALTO", (x0, y0), DIM)
    n, tot = st.get("salto") or 0, st.get("total") or 0
    put(surf, F["num"], f"{n} / {tot}" if tot else "—", (x0, y0 + 10), WHITE if activo else ORANGE, 228)
    dest, cls = st.get("dest"), st.get("clase") or ""
    put(surf, F["btn"], (dest or "sin ruta").upper(), (x0, y0 + 48), WHITE if dest else DIM, 228)
    if cls:
        pel = cls.startswith(AS_PELIG)
        rep = as_repostable(cls)
        put(surf, F["small"], f"estrella {cls} · " + ("PELIGROSA" if pel else "REPOSTABLE" if rep else "no repostable"),
            (x0, y0 + 68), RED if pel else GREEN if rep else DIM, 228)
    put(surf, F["tiny"], "FASE", (x0, y0 + 86), DIM)
    put(surf, F["btn"], st.get("fase") or "—", (x0, y0 + 96), ORANGE, 228)
    pr = a14_num(st) if opt_on("asnueve") else st.get("proc")      # v2.14: del 1 al 9 (parte 83)
    rep_n = st.get("repostajes") or 0
    txt = f"PROCESO {pr}" if pr else "PROCESO —"
    if rep_n:
        txt += f" · {rep_n} repostaje{'' if rep_n == 1 else 's'}, {st.get('recogido') or 0:.0f} t"
    elif pr:
        txt += " · repostar" if pr == 2 else " · turbo y fuera"
    put(surf, F["small"], txt, (x0, y0 + 116), DIM, 228)
    # --- derecha: combustible, temperatura, contador y medias ---
    X, X1 = 246, W - 8
    pygame.draw.line(surf, DIM, (X - 8, y0), (X - 8, y0 + 130))
    fuel, cap = st.get("fuel"), st.get("cap")
    put(surf, F["tiny"], "COMBUSTIBLE", (X, y0), DIM)
    if fuel is not None and cap:
        pct = max(0.0, min(1.0, fuel / cap))
        c_ = RED if pct < 0.25 else ORANGE if pct < 0.5 else GREEN
        put(surf, F["small"], f"{fuel:.1f} t · {pct * 100:.0f} %", (X1, y0 - 2), c_, anchor="topright")
        bar = pygame.Rect(X, y0 + 13, X1 - X, 8)
        pygame.draw.rect(surf, DIM, bar, 1)
        pygame.draw.rect(surf, c_, (bar.x + 1, bar.y + 1, int((bar.w - 2) * pct), bar.h - 2))
    else:
        put(surf, F["small"], "—", (X1, y0 - 2), DIM, anchor="topright")
    tmp = st.get("temp")
    put(surf, F["tiny"], "TEMPERATURA", (X, y0 + 26), DIM)
    tc = RED if (tmp or 0) >= 115 or st.get("calor") else ORANGE if (tmp or 0) >= 95 else WHITE
    put(surf, F["small"], (f"{tmp} %" if tmp is not None else "—") + (" · ¡CALOR!" if st.get("calor") else ""),
        (X1, y0 + 24), tc, anchor="topright")
    y = y0 + 42
    pygame.draw.line(surf, DIM, (X, y), (X1, y)); y += 4
    ns, dist, seg, gasto = st.get("saltos") or 0, st.get("dist") or 0.0, st.get("seg") or 0, st.get("gasto") or 0.0
    put(surf, F["tiny"], "CONTADOR DEL VIAJE", (X, y), DIM); y += 11
    cols = (X, X + (X1 - X) // 3, X + 2 * (X1 - X) // 3)
    for cx, val, lab in zip(cols, (str(ns), f"{dist:.0f}", _as_mmss(seg)), ("saltos", "años luz", "tiempo")):
        put(surf, F["btn"], val, (cx, y), WHITE, (X1 - X) // 3 - 4)
        put(surf, F["tiny"], lab, (cx, y + 19), DIM)
    y += 34
    put(surf, F["tiny"], "MEDIAS POR SALTO", (X, y), DIM); y += 11
    sr = f"{AS_SR['suma'] / AS_SR['cuenta']:.0f} s" if AS_SR["cuenta"] else "—"
    med = (f"{seg / ns:.0f} s", sr, f"{dist / ns:.1f} al", f"{gasto / ns:.2f} t") if ns else ("—", "—", "—", "—")
    c4 = [X + i * (X1 - X) // 4 for i in range(4)]
    for cx, val, lab in zip(c4, med, ("tiempo", "sin repost.", "distancia", "combust.")):
        put(surf, F["btn"], val, (cx, y), (BLUE if val != "—" else DIM), (X1 - X) // 4 - 3)
        put(surf, F["tiny"], lab, (cx, y + 19), DIM, (X1 - X) // 4 - 3)
    # --- registro ---
    yl = TOP + 154
    pygame.draw.line(surf, DIM, (8, yl - 3), (W - 8, yl - 3))
    lineas = list(AS["log"])[-5:]
    if not lineas:
        put(surf, F["tiny"], "el registro del autosalto sale aquí", (8, yl), DIM)
    for i, ln_ in enumerate(lineas):
        c_ = WHITE if i == len(lineas) - 1 else (150, 150, 150)
        if "[PANEL]" in ln_ or "[PC]" in ln_:
            c_ = BLUE
        put(surf, F["tiny"], ln_, (8, yl + i * 12), c_, W - 16)
    # --- botones ---
    sure = now < AS["sure"]
    _as_btn(surf, AS_BTN["iniciar"], "¿SEGURO? TOCA" if sure else "INICIAR", DIM if activo else GREEN, sure,
            flash.get((230, "iniciar"), 0) > now)
    _as_btn(surf, AS_BTN["parar"], "PARAR", RED, activo, flash.get((230, "parar"), 0) > now)
    hint = "toca otra vez para arrancar" if sure else "el juego delante en el PC" if not activo else "PARAR = tecla FIN"
    put(surf, F["tiny"], hint, (324, H - 30), DIM, W - 330)

def tap_autosalto(x, y):
    now = time.time()
    if AS_BTN["iniciar"].inflate(4, 4).collidepoint(x, y):
        if as_estado(now)[2] and now >= AS["sure"]:
            set_alert("YA ESTÁ EN MARCHA", "usa PARAR para pararlo", ORANGE, 2)
            return
        tap_flash((230, "iniciar"))
        if now < AS["sure"]:
            AS["sure"] = 0
            as_orden("INICIAR")
        else:
            AS["sure"] = now + 3
    elif AS_BTN["parar"].inflate(4, 4).collidepoint(x, y):
        tap_flash((230, "parar"))
        AS["sure"] = 0
        as_orden("PARAR")

VIEWS[230] = view_autosalto

_on_tap_v24b5 = on_tap

def on_tap(x, y):
    if ui.get("view") == 230 and not ui.get("idle_on") and y >= TOP:
        tap_autosalto(x, y)
        TAP_EV.set()
        return
    return _on_tap_v24b5(x, y)

# en el MENÚ nuevo (1280x800): con el adaptador, como PLANETA
LZ_PANEL[230] = lz_adaptada(230)

CHANGES.append(("2.4b5", "AUTOSALTO en 3 NAVEGACIÓN: INICIAR / PARAR el autosalto del PC, estado, contador de saltos con medias y registro; necesita el sender v1.0b23 y el autosalto v0.36"))
CHANGES.append(("2.4b5b", "AUTOSALTO: nueva media de TIEMPO SIN REPOSTAR (no cuenta los saltos en que se paró a repostar), junto a la media de tiempo de siempre"))
PANEL_VER = "v2.4b5b · 06/12/2026 12:10"
