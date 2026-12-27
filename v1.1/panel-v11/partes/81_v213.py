# Panel v2.13 «HOTSPOTS» (parte 81) · solo cambia el panel (sigue el sender v1.0b28)
#   1) 10 MINERÍA > pestaña HOTSPOTS (240): eliges un mineral y salen los anillos más cercanos, con los OVERLAPS y las zonas
#      RES marcados. Filtros: TODOS · OVERLAP · RES · CERCA DE CDSN (20 al). Un toque copia el sistema en el PC (Ctrl+V).
#   2) AL LLEGAR A UN ANILLO: aviso con voz (y al robot) con sus hotspots, sin lanzar sondas. Salen también en MINERÍA y en
#      YACIMIENTOS mientras no lo sondees tú.
#   3) ROBOT: «¿dónde hay platino cerca?», «¿dónde hay un overlap de painita?», «¿qué hotspots hay aquí?».
# De dónde salen los datos (el más nuevo manda):
#   - la base de EliteMining, de CMDR ViperDude (github.com/Viper-Dude/EliteMining, GPLv3): 16.400 anillos. NO va en el zip ni
#     en nuestro GitHub: la baja la Pi de allí (13 MB) y se queda solo con lo que usa (datos_robot/hotspots.db, 3 MB). Mira
#     cada 30 días si hay otra. No es en directo y cubre sobre todo la burbuja;
#   - los que el escucha ve en los sistemas de CDSN (faccion.json);
#   - los anillos que sondeas tú: se guardan en datos_robot/panel.db.
# ALERTAS > «HOTSPOTS: BASE DE ANILLOS» (apagado: ni baja, ni busca, ni rellena nada) y «HOTSPOTS: AVISO AL LLEGAR A UN
# ANILLO». Sin CPU extra: solo busca al tocar un botón o al cambiar de sistema, en un hilo aparte.

EV_LIST.append(("hotspots", "HOTSPOTS: BASE DE ANILLOS"))
EV_LIST.append(("hotanillo", "HOTSPOTS: AVISO AL LLEGAR A UN ANILLO"))
MENU[240] = "HOTSPOTS"
TABS.append([(10, "MINERÍA"), (240, "HOTSPOTS")])

_HS_REPO, _HS_RUTA = "https://raw.githubusercontent.com/Viper-Dude/EliteMining/", "/app/data/UserDb%20for%20install/user_data.db"
HS_URLS = [_HS_REPO + v_ + _HS_RUTA for v_ in ("main", "f55534ae1dae9beedbfee5699a0ab45dfe2f7593")]   # la de hoy y la probada
HS_DB = os.path.join(PANEL_DIR, "datos_robot", "hotspots.db")
HS_DIAS, HS_MAX_B, HS_MIN_FILAS, HS_LY = 30, 80 << 20, 20000, 20.0

# nombre en la base, en español, y los trozos con los que se reconoce (juego en español o inglés, y el oído del robot).
# El orden es el de interés: así se ordenan los hotspots de un anillo (antes, los que tienen overlap o RES)
HS_MIN = [("Platinum", "Platino", ("platin",)), ("Painite", "Painita", ("painit",)),
          ("Low Temperature Diamonds", "Diamantes BT", ("diamant", "diamond", "lowtemp", "ltd")), ("Tritium", "Tritio", ("triti",)),
          ("Bromellite", "Bromelita", ("bromel",)), ("Monazite", "Monacita", ("monaci", "monazi")),
          ("Musgravite", "Musgravita", ("musgrav",)), ("Grandidierite", "Grandidierita", ("grandidi",)),
          ("Alexandrite", "Alejandrita", ("alejandr", "alexandr")), ("Serendibite", "Serendibita", ("serendib",)),
          ("Benitoite", "Benitoíta", ("benitoi",)), ("Void Opals", "Ópalos del vacío", ("opal", "voidopal")),
          ("Rhodplumsite", "Rodplumsita", ("rodplum", "rhodplum"))]
HS_TIPO = {"Metallic": "METÁLICO", "Metalic": "METÁLICO", "Metal Rich": "RICO EN METAL", "Rocky": "ROCOSO", "Icy": "HELADO"}
HS_RESV = {"Pristine": "PRÍSTINAS", "Major": "MAYORES", "Common": "COMUNES", "Low": "BAJAS", "Depleted": "AGOTADAS"}
HS_RES = ((1, "Hazardous", "RES PELIGROSA", RED), (2, "High", "RES ALTA", ORANGE), (4, "Normal", "RES NORMAL", YELLOW),
          (8, "Low", "RES BAJA", GREY))
HS_MODOS = (("", "TODOS"), ("ov", "OVERLAP"), ("res", "RES"), ("cdsn", "CERCA DE CDSN"))
HS_SRC = {"base": "EliteMining", "cdsn": "CDSN", "mio": "tu sonda"}
HS = {"base": None, "fase": "", "pct": 0, "err": "", "sig": 0.0, "fallos": 0, "ev": threading.Event(), "lock": threading.RLock(),
      "ver": 0, "mios": None, "cdsn": {}, "cdsn_de": None, "casa": {}, "casa_l": set(), "otros": None, "sis": None, "sis_pide": None,
      "rk": None, "pk": None, "res": [], "pg": 0, "visto": (None, False), "aqui": None, "j": "", "ult": {}, "cop": ("", 0.0)}

def hs_min_de(nombre):
    """Índice en HS_MIN del nombre que da el juego («Low Temp. Diamonds», «Platino»...), o None si no es un mineral de anillo."""
    j = re.sub(r"[^a-z]", "", _norm(nombre))
    return next((i for i, (_, _, tr) in enumerate(HS_MIN) if any(j.startswith(x) or (len(x) > 4 and x in j) for x in tr)), None)

def hs_corta(anillo, sis):
    """«Catun 4 A Ring» -> «4 A»"""
    a = (anillo or "").strip()
    if sis and a.lower().startswith(sis.lower() + " "):
        a = a[len(sis) + 1:]
    return a[:-5].strip() if a.lower().endswith(" ring") else a

# ---------------------------------------------------------------------------------------------------------------
# La base: bajarla, comprobarla y quedarse con lo que se usa
# ---------------------------------------------------------------------------------------------------------------
def hs_lee(sql, args=()):
    c = _sq.connect("file:" + _up.quote(HS_DB) + "?mode=ro&immutable=1", uri=True, timeout=5)
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()

def hs_abre():
    """Datos de la base guardada (None si no hay). Si está estropeada, se borra y se vuelve a bajar."""
    if not os.path.exists(HS_DB):
        return None
    try:
        m = dict(hs_lee("SELECT k, v FROM meta"))
        return {"n": int(m["n"]), "fecha": m.get("fecha") or "", "rev": float(m.get("rev") or 0), "etag": m.get("etag") or ""}
    except Exception as e:
        log_exc("hotspots: base estropeada, se baja otra vez", e)
        try:
            os.remove(HS_DB)
        except OSError:
            pass
        return None

def hs_txt_ok(v, n=80):
    return isinstance(v, str) and 0 < len(v) <= n

def hs_num(v, tope):
    return float(v) if isinstance(v, (int, float)) and abs(v) < tope else None

def hs_convierte(orig, dest, etag):
    """Saca de la base de EliteMining solo lo que se usa. No se fía de nada: es un fichero que viene de fuera."""
    with open(orig, "rb") as fh:
        if fh.read(16) != b"SQLite format 3\0":
            raise ValueError("lo que ha llegado no es la base")
    s = _sq.connect("file:" + _up.quote(orig) + "?mode=ro&immutable=1", uri=True)
    try:
        s.execute("PRAGMA trusted_schema=OFF"); s.execute("PRAGMA cell_size_check=ON")
        if s.execute("SELECT type FROM sqlite_master WHERE name='hotspot_data'").fetchall() != [("table",)]:
            raise ValueError("la base ha cambiado de formato")
        cols = ("system_name", "body_name", "material_name", "hotspot_count", "x_coord", "y_coord", "z_coord", "ring_type",
                "ls_distance", "reserve_level", "overlap_tag", "res_tag", "scan_date")
        if not set(cols) <= {r[1] for r in s.execute("PRAGMA table_info(hotspot_data)")}:
            raise ValueError("la base ha cambiado de formato")
        if s.execute("PRAGMA quick_check(1)").fetchone()[0] != "ok":
            raise ValueError("la base ha llegado rota")
        IM = {k: i for i, (k, _, _) in enumerate(HS_MIN)}
        A, H, pos, fecha = {}, {}, {}, ""
        for n, f in enumerate(s.execute(f"SELECT {', '.join(cols)} FROM hotspot_data")):
            if n % 400 == 0:
                time.sleep(0.004)                          # que el panel siga dibujando
            sis, an, mi, c, x, y, z, tipo, ls, rsv, ov, rs, t = f
            m = IM.get(mi)
            if m is None or not hs_txt_ok(sis) or not hs_txt_ok(an) or not isinstance(c, int) or not 0 < c < 100:
                continue
            an, e = hs_corta(an, sis), re.match(r"(.+ [A-Z][A-Z]-[A-Z] [a-h]\d+(?:-\d+)?) (.+)$", sis)
            if e:                                          # «Col 285 Sector VO-Z c14 AB»: la estrella no es del nombre del sistema
                sis, an = e.group(1), f"{e.group(2)} {an}"
            k = (sis, an)
            p = tuple(hs_num(v, 1e5) for v in (x, y, z))
            if None not in p:
                pos.setdefault(sis, p)
            a = A.setdefault(k, [len(A) + 1, "", "", None])
            a[1] = a[1] or HS_TIPO.get(tipo, "")
            a[2] = a[2] or (HS_RESV.get(rsv, "") if isinstance(rsv, str) else "")
            if a[3] is None and hs_num(ls, 1e8) is not None and ls >= 0:
                a[3] = float(ls)
            nov = int(ov[0]) if isinstance(ov, str) and ov[:1].isdigit() else 0
            bits = sum(b for b, en, _, _ in HS_RES if isinstance(rs, str) and en in rs)
            H[(m, a[0])] = (max(c, min(nov, 9)), min(nov, 9), bits)     # un overlap triple son, al menos, 3 hotspots
            if hs_txt_ok(t, 40) and re.match(r"20\d\d-\d\d-\d\d", t):
                fecha = max(fecha, t[:10])
    finally:
        s.close()
    if len(H) < HS_MIN_FILAS:
        raise ValueError(f"la base solo trae {len(H)} hotspots")
    if os.path.exists(dest):
        os.remove(dest)
    d_ = _sq.connect(dest)
    try:
        d_.executescript("""CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE a (id INTEGER PRIMARY KEY, sis TEXT, an TEXT, x REAL, y REAL, z REAL, tipo TEXT, res TEXT, ls REAL);
            CREATE TABLE h (m INTEGER, a INTEGER, n INTEGER, ov INTEGER, rs INTEGER, PRIMARY KEY (m, a)) WITHOUT ROWID;""")
        d_.executemany("INSERT INTO a VALUES (?,?,?,?,?,?,?,?,?)",
                       ((v[0], k[0], k[1], *(pos.get(k[0]) or (None, None, None)), v[1], v[2], v[3]) for k, v in A.items()))
        d_.executemany("INSERT INTO h VALUES (?,?,?,?,?)", ((k[0], k[1], *v) for k, v in H.items()))
        d_.executescript("CREATE INDEX i_sis ON a (sis COLLATE NOCASE); CREATE INDEX i_a ON h (a);")
        d_.executemany("INSERT INTO meta VALUES (?,?)", [("n", str(len(A))), ("h", str(sum(v[0] for v in H.values()))), ("fecha", fecha),
                                                         ("rev", str(time.time())), ("etag", etag)])
        d_.commit()
    finally:
        d_.close()
    return len(A)

def hs_baja(url, etag):
    """Baja la base a un temporal. Devuelve (fichero, etag), o (None, etag) si la que hay sigue siendo la última."""
    cab = {"User-Agent": "PanelEliteRPi/2.13"}
    if etag:
        cab["If-None-Match"] = etag
    os.makedirs(os.path.dirname(HS_DB), exist_ok=True)
    if shutil.disk_usage(os.path.dirname(HS_DB)).free < 150 << 20:
        raise ValueError("queda poco sitio en la tarjeta SD")
    try:
        with _ur.urlopen(_ur.Request(url, headers=cab), timeout=30) as r_, open(HS_DB + ".bajada", "wb") as fh:
            tot, n = int(r_.headers.get("Content-Length") or 0), 0
            while True:
                b = r_.read(1 << 16)
                if not b:
                    break
                n += len(b)
                if n > HS_MAX_B:
                    raise ValueError("la base es demasiado grande")
                fh.write(b)
                HS["pct"] = min(99, 100 * n // tot) if tot else 0
            if tot and n != tot:
                raise ValueError("la descarga se ha cortado")
            return HS_DB + ".bajada", r_.headers.get("ETag") or ""
    except _ur.HTTPError as e:
        if e.code == 304:
            return None, etag
        raise ValueError(f"GitHub contesta {e.code}")

def hs_al_dia():
    """Baja la base si no hay, o mira si hay otra si han pasado 30 días."""
    b, now = HS["base"], time.time()
    if now < HS["sig"] or (b and 0 <= now - b["rev"] < HS_DIAS * 86400):
        return
    err = ""
    for url in HS_URLS if not b else HS_URLS[:1]:          # la probada, solo si no hay ninguna
        try:
            HS.update(fase="BAJANDO", pct=0)
            fich, etag = hs_baja(url, b["etag"] if b else "")
            if fich is None:                               # sigue siendo la última: se apunta que se ha mirado
                c = _sq.connect(HS_DB)
                c.execute("UPDATE meta SET v=? WHERE k='rev'", (str(now),)); c.commit(); c.close()
                plog("HOTSPOTS: la base sigue siendo la última")
            else:
                HS["fase"] = "PREPARANDO"
                n = hs_convierte(fich, HS_DB + ".nueva", etag)
                os.replace(HS_DB + ".nueva", HS_DB)
                plog(f"HOTSPOTS: base de EliteMining lista, {n} anillos en {time.time() - now:.0f} s")
            HS.update(base=hs_abre(), err="", fallos=0, sig=0.0)
            hs_cambio()
            break
        except Exception as e:
            t_ = "la base ha llegado rota" if isinstance(e, _sq.Error) else str(e) if isinstance(e, ValueError) else \
                "sin conexión con GitHub" if isinstance(e, (_ur.URLError, TimeoutError, ConnectionError)) else f"error {type(e).__name__}"
            err = err or t_                                # se enseña lo que ha pasado con la de hoy
            plog(f"HOTSPOTS: {t_} · {type(e).__name__}: {str(e)[:120]}")
    else:
        HS["fallos"] += 1                                  # se reintenta a los 10 min, 1 h, 6 h y luego cada día
        HS.update(err=err, sig=now + (600, 3600, 21600, 86400)[min(HS["fallos"], 4) - 1])
    HS["fase"] = ""
    for x in (".bajada", ".nueva"):
        if os.path.exists(HS_DB + x):
            os.remove(HS_DB + x)

def hs_loop():
    try:
        os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)     # este hilo cede el paso al resto del panel
    except (AttributeError, OSError):
        pass
    HS["base"] = hs_abre()
    hs_mios_carga()
    hs_cambio()
    HS["ev"].wait(40)                                      # primero que arranque el panel
    while True:
        HS["ev"].clear()
        try:
            if opt_on("hotspots"):
                hs_al_dia()
        except Exception as e:
            HS["fase"] = ""
            log_exc("hotspots", e)
        HS["ev"].wait(600)

# ---------------------------------------------------------------------------------------------------------------
# Un anillo: {sis, an, pos, tipo, res, ls, min: {mineral: (cuántos, overlap, RES)}, src}
# ---------------------------------------------------------------------------------------------------------------
def hs_cambio():
    """Ha cambiado algún dato: lo calculado antes ya no vale."""
    with HS["lock"]:
        HS["ver"] += 1
        HS["otros"] = None

def hs_filas(donde, args=(), resto=""):
    """Anillos de la base con todos sus minerales, en el orden de la consulta."""
    fs = hs_lee(f"SELECT id, sis, an, x, y, z, tipo, res, ls FROM a WHERE {donde} {resto}", args)
    out = {f[0]: {"sis": f[1], "an": f[2], "pos": f[3:6] if f[3] is not None else None, "tipo": f[6], "res": f[7], "ls": f[8],
                  "min": {}, "src": "base"} for f in fs}
    ids = list(out)
    for i in range(0, len(ids), 500):
        g = ids[i:i + 500]
        for a, m, n, ov, rs in hs_lee(f"SELECT a, m, n, ov, rs FROM h WHERE a IN ({','.join('?' * len(g))})", g):
            out[a]["min"][m] = (n, ov, rs)
    return list(out.values())

def hs_junta(nuevo, base):
    """El dato nuevo manda en cuántos hotspots hay; el overlap, la RES, el tipo y la distancia los pone la base."""
    if not base:
        return nuevo
    r = dict(nuevo, min={m: (v[0],) + tuple(base["min"].get(m, (0, 0, 0))[1:]) for m, v in nuevo["min"].items()})
    for k in ("pos", "tipo", "res", "ls"):
        if r.get(k) in (None, ""):
            r[k] = base.get(k)
    return r

def hs_otros():
    """{(sistema, anillo): anillo} de CDSN y de los tuyos (los tuyos mandan), ya juntados con la base."""
    with HS["lock"]:
        if HS["otros"] is not None:
            return HS["otros"]
        ver, O = HS["ver"], dict(HS["cdsn"])
        O.update(HS["mios"] or {})
    B = {}
    if HS["base"]:
        for s_ in {k[0] for k in O}:
            for r in hs_filas("sis = ? COLLATE NOCASE", (s_,)):
                B[(s_, r["an"].lower())] = r
    O = {k: hs_junta(r, B.get(k)) for k, r in O.items()}
    with HS["lock"]:
        if HS["ver"] == ver:
            HS["otros"] = O
    return O

def hs_del_sistema(sis):
    """{anillo: datos} de un sistema, de las tres fuentes."""
    k0 = (sis or "").lower()
    out = {r["an"].lower(): r for r in hs_filas("sis = ? COLLATE NOCASE", (sis,))} if HS["base"] and k0 else {}
    out.update({k[1]: r for k, r in hs_otros().items() if k[0] == k0})
    return out

def hs_orden(r):
    """Los minerales de un anillo: antes los que tienen overlap o RES, y luego por interés."""
    return sorted(r["min"].items(), key=lambda kv: (-kv[1][1], -(kv[1][2] & 1), -min(kv[1][2], 1), kv[0]))

def hs_dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5

def hs_cumple(r, m, modo):
    if m is not None and m not in r["min"]:
        return False
    i = {"ov": 1, "res": 2}.get(modo)
    return i is None or any(v[i] for k, v in r["min"].items() if m is None or k == m)

def hs_cdsn_cerca(P_, casa):
    """Para cada posición, (distancia, nombre) del sistema de CDSN más cercano."""
    q, noms, out = np.array(list(casa.values()), dtype=float), list(casa), []
    for i in range(0, len(P_), 512):                       # por bloques: poca memoria
        D = ((np.array(P_[i:i + 512], dtype=float)[:, None, :] - q[None, :, :]) ** 2).sum(axis=2)
        out += [(float(D[k, x]) ** 0.5, noms[x]) for k, x in enumerate(D.argmin(axis=1))]
    return out

def hs_buscar(m, modo, pos, n=60):
    """Los n anillos más cercanos a pos con el mineral m (None = cualquiera): [(distancia, anillo, CDSN más cercano)]."""
    otros, casa, R = hs_otros(), HS["casa"], []
    if modo == "cdsn" and not casa:
        return []
    if HS["base"]:
        cond, args = ["x IS NOT NULL"], []
        h_ = [c for c, si in ((f"m = {int(m or 0)}", m is not None), ("ov > 0", modo == "ov"), ("rs > 0", modo == "res")) if si]
        if h_:
            cond.append(f"id IN (SELECT a FROM h WHERE {' AND '.join(h_)})")
        resto = f"ORDER BY (x-?)*(x-?)+(y-?)*(y-?)+(z-?)*(z-?) LIMIT {n + len(otros)}"
        if modo == "cdsn":                                 # el recuadro con todos vuestros sistemas y, dentro, los de a 20 al
            for i, e in enumerate("xyz"):
                v = [q[i] for q in casa.values()]
                cond.append(f"{e} BETWEEN ? AND ?"); args += [min(v) - HS_LY, max(v) + HS_LY]
            fs = hs_lee(f"SELECT id, x, y, z FROM a WHERE {' AND '.join(cond)}", args)
            ids = sorted((hs_dist(pos, f[1:]), f[0]) for f, c in zip(fs, hs_cdsn_cerca([f[1:] for f in fs], casa)) if c[0] <= HS_LY)
            cond, args = [f"id IN ({','.join(str(i) for _, i in ids[:n + len(otros)])})"], []
        R = [r for r in hs_filas(" AND ".join(cond), args + [v for p in pos for v in (p, p)], resto)
             if (r["sis"].lower(), r["an"].lower()) not in otros]
    R += [r for r in otros.values() if r["pos"] and hs_cumple(r, m, modo)]
    C = hs_cdsn_cerca([r["pos"] for r in R], casa) if modo == "cdsn" else [None] * len(R)
    cuantos = lambda r: r["min"][m][0] if m is not None else sum(v[0] for v in r["min"].values())
    return sorted(((hs_dist(pos, r["pos"]), r, c) for r, c in zip(R, C) if not c or c[0] <= HS_LY),
                  key=lambda x: (round(x[0], 2), x[1]["sis"], -cuantos(x[1]), x[1]["an"]))[:n]

# ---------------------------------------------------------------------------------------------------------------
# Los otros datos: CDSN (faccion.json) y los anillos que sondeas tú
# ---------------------------------------------------------------------------------------------------------------
def hs_cdsn_mira():
    D = FACD["data"]
    if D is None or D is HS["cdsn_de"]:
        return
    C, casa = {}, {}
    for s_, v in (D.get("sistemas") or {}).items():
        if not isinstance(v, dict) or v.get("fuera") or not v.get("inf"):
            continue                                       # ya no es de CDSN
        p = v.get("pos")
        p = tuple(p) if isinstance(p, (list, tuple)) and len(p) == 3 and None not in p else None
        if p:
            casa[s_] = p
        for an, h in (v.get("hot") or {}).items():
            mins = {hs_min_de(k): (int(c), 0, 0) for k, c in h.items() if k != "t" and hs_min_de(k) is not None and c}
            if mins:
                a = hs_corta(an, s_)
                C[(s_.lower(), a.lower())] = {"sis": s_, "an": a, "pos": p, "tipo": "", "res": "", "ls": None, "min": mins, "src": "cdsn"}
    igual = C == HS["cdsn"] and casa == HS["casa"]
    HS.update(cdsn_de=D, cdsn=C, casa=casa, casa_l={s_.lower() for s_ in casa})
    if not igual:
        hs_cambio()

def hs_mios_carga():
    M = {}
    try:
        with DB["lock"]:
            db().execute("CREATE TABLE IF NOT EXISTS anillos (sis TEXT, an TEXT, x REAL, y REAL, z REAL, tipo TEXT, res TEXT, mins TEXT, "
                         "t REAL, PRIMARY KEY (sis, an))")
            fs = db().execute("SELECT sis, an, x, y, z, tipo, res, mins FROM anillos").fetchall()
        for sis, an, x, y, z, tipo, res, mins in fs:
            M[(sis.lower(), an.lower())] = {"sis": sis, "an": an, "pos": (x, y, z) if x is not None else None, "tipo": tipo, "res": res,
                                            "ls": None, "min": {int(k): (int(n), 0, 0) for k, n in json.loads(mins).items()}, "src": "mio"}
    except Exception as e:
        log_exc("hotspots: los tuyos", e)
    HS["mios"] = M

def hs_guarda(L):
    try:
        with DB["lock"]:
            db().executemany("INSERT OR REPLACE INTO anillos VALUES (?,?,?,?,?,?,?,?,?)",
                             [(r["sis"], r["an"], *(r["pos"] or (None, None, None)), r["tipo"], r["res"],
                               json.dumps({k: v[0] for k, v in r["min"].items()}), time.time()) for r in L])
            db().commit()
    except Exception as e:
        log_exc("hotspots: guardar", e)

def hs_apunta(d, O, sis):
    """Lo que has sondeado tú (o ya estaba en tus journals): se guarda y manda sobre lo demás."""
    p, L = d.get("starpos"), []
    if HS["mios"] is None or not O.get("planet") or (O is HS["visto"][0] and bool(p) == HS["visto"][1]):
        return
    HS["visto"] = (O, bool(p))
    for nom, cls, hot in O.get("rings") or []:
        mins = {hs_min_de(n): (int(c), 0, 0) for n, c in hot or [] if hs_min_de(n) is not None and c}
        if not mins:
            continue
        an = hs_corta(f"{O['planet']} {nom}", sis)
        k, r = (sis.lower(), an.lower()), {"sis": sis, "an": an, "pos": tuple(p) if p and len(p) == 3 and None not in p else None,
                                           "tipo": cls or "", "res": O.get("reserve") or "", "ls": None, "min": mins, "src": "mio"}
        v = HS["mios"].get(k)
        if v is None or v["min"] != mins or (r["pos"] and not v["pos"]):
            HS["mios"][k] = r
            L.append(r)
    if L:
        hs_cambio()
        threading.Thread(target=hs_guarda, args=(L,), daemon=True).start()

# ---------------------------------------------------------------------------------------------------------------
# Con cada paquete: el sistema donde estás, YACIMIENTOS y la llegada a un anillo
# ---------------------------------------------------------------------------------------------------------------
def hs_aqui(d):
    """Nombre completo del anillo donde estás, o «»."""
    d = d or {}
    b = d.get("body") or ""
    return ((d.get("rings") or {}).get("here") or "") or (b if b.endswith(" Ring") else "" if b else HS["j"])

def hs_info(d):
    """Los datos del anillo donde estás, o None."""
    a, S = hs_aqui(d), HS["sis"]
    if not a or not S or S["s"] != (d.get("system") or ""):
        return None
    return S["r"].get(hs_corta(a, S["s"]).lower())

def hs_carga(sis, ver):
    try:
        S = {"s": sis, "ver": ver, "r": hs_del_sistema(sis)}
    except Exception as e:
        log_exc("hotspots: sistema", e)
        S = {"s": sis, "ver": ver, "r": {}}
    HS["sis"] = S
    with lock:                                             # con los paquetes iguales no se vuelve a leer: se rellena ahora
        d = state["data"]
        if d and (d.get("system") or "") == sis:
            hs_rellena(d, sis)

def hs_rellena(d, sis):
    """YACIMIENTOS: los hotspots de los anillos que no has sondeado, con su origen."""
    R, S = d.get("rings") or {}, HS["sis"]
    O = R.get("orig") or R                                 # lo que mandó el sender, sin lo que añade el panel
    if not O.get("planet") or not S or S["s"] != sis or R.get("hs") == S["ver"]:
        return
    pl, L, vistos, puesto = hs_corta(O["planet"], sis), [], set(), False
    if pl.lower() == sis.lower():
        pl = ""                                            # anillos de la estrella
    def fila(nom, cls, r):
        hot = []
        for m, (n, ov, rs) in hs_orden(r):
            et = [x for x in (f"OVERLAP {ov}x" if ov else "", next((t for b, _, t, _ in HS_RES if rs & b), "")) if x]
            hot.append([HS_MIN[m][1] + (f" ({', '.join(et)})" if et else ""), n])
        return [nom, " · ".join(x for x in (cls or r["tipo"], "según " + HS_SRC[r["src"]]) if x), hot]
    for nom, cls, hot in O.get("rings") or []:
        k = (pl + " " + hs_corta(nom, "")).strip().lower()
        r = S["r"].get(k)
        vistos.add(k)
        if not hot and r:
            L.append(fila(nom, cls, r)); puesto = True
        else:
            L.append([nom, cls, hot])
    for k, r in S["r"].items():                            # anillos del planeta que el sender aún no conoce
        if k not in vistos and k.rpartition(" ")[0] == pl.lower():
            L.append(fila(r["an"].split()[-1] + " Ring", "", r)); puesto = True
    d["rings"] = dict(O, rings=sorted(L, key=lambda x: x[0]) if puesto else O.get("rings"), orig=O, hs=S["ver"])

def hs_llega(a, sis):
    """En su hilo: espera a tener los datos y a que no haya otro aviso puesto, y lo dice."""
    for _ in range(60):
        S, now = HS["sis"], time.time()
        if HS["aqui"] != a:
            return
        if S and S["s"] == sis:
            r = S["r"].get(hs_corta(a, sis).lower())
            if not r or not r["min"]:
                return                                     # no se sabe nada de él: YACIMIENTOS dirá que lances la sonda
            ocupado = (xa.get("a") and now < xa["a"]["until"]) or (ui.get("alert") and now < ui["alert"]["until"])
            if not ocupado:
                HS["ult"][a] = now
                with lock:                                 # como los demás avisos: sin cruzarse con los del paquete
                    hs_avisa(r)
                return
        time.sleep(0.5)

def hs_etiqueta(ov, rs):
    """[(texto, color)] de un hotspot: overlap y RES."""
    out = [(f"OVERLAP {'TRIPLE' if ov > 2 else 'DOBLE'}", PURPLE)] if ov else []
    return out + [(t, c) for b, _, t, c in HS_RES if rs & b][:1]

def hs_con(ov, rs):
    """« con overlap doble y RES peligrosa»"""
    e = [t.lower().replace("res ", "RES ") for t, _ in hs_etiqueta(ov, rs)]
    return " con " + " y ".join(e) if e else ""

def hs_avisa(r):
    L = hs_orden(r)
    m, (n, ov, rs) = L[0]
    voz = ", ".join(f"{v[0]} DE {HS_MIN[k][1].upper()}" + hs_con(v[1], v[2]).upper() for k, v in L[:3])
    otros = " · ".join(f"{HS_MIN[k][1]} x{v[0]}" + "".join(" " + t for t, _ in hs_etiqueta(v[1], v[2])) for k, v in L[1:])
    _xa_show("hotanillo", col=GREEN, title=f"ANILLO {r['an']}: HOTSPOTS", big=voz, corto=f"{HS_MIN[m][1].upper()} x{n}",
             lines=hs_etiqueta(ov, rs) + ([(otros, WHITE)] if otros else []), secs=8)

def hs_paquete(d):
    if not opt_on("hotspots"):
        R = d.get("rings") or {}
        if R.get("orig"):
            d["rings"] = R["orig"]                         # recién apagado: vuelve lo del sender
        return
    hs_cdsn_mira()
    sis = d.get("system") or ""
    if not sis:
        return
    R = d.get("rings") or {}
    hs_apunta(d, R.get("orig") or R, sis)
    S = HS["sis"]
    if (not S or S["s"] != sis or S["ver"] != HS["ver"]) and HS["sis_pide"] != (sis, HS["ver"]):
        HS["sis_pide"] = (sis, HS["ver"])
        threading.Thread(target=hs_carga, args=(sis, HS["ver"]), daemon=True).start()
    hs_rellena(d, sis)
    if d.get("Flags", 0) & (1 << 4 | 1 << 30 | 1):         # supercrucero, salto o atracado: ya no estás en el anillo
        HS["j"] = ""
    a, antes = hs_aqui(d), HS["aqui"]
    if a != antes:
        HS["aqui"] = a
        if a and antes is not None and ev_on("hotanillo") and time.time() - HS["ult"].get(a, 0) > 1800:
            threading.Thread(target=hs_llega, args=(a, sis), daemon=True).start()

_handle_note_v213 = handle_note

def handle_note(kind, text):
    if kind == "arrive":                                   # salida del supercrucero según el journal, por si Status.json no da el anillo
        p = (text or "").split("|")
        HS["j"] = p[2] if len(p) > 3 and p[3] == "PlanetaryRing" and p[2].endswith(" Ring") else ""
    return _handle_note_v213(kind, text)

_mkt_recuenta_v213 = mkt_recuenta

def mkt_recuenta(d):
    try:
        hs_paquete(d)
    except Exception as e:
        log_exc("hotspots: paquete", e)
    return _mkt_recuenta_v213(d)

# ---------------------------------------------------------------------------------------------------------------
# 240 HOTSPOTS
# ---------------------------------------------------------------------------------------------------------------
def hs_elegido():
    """(mineral o None, filtro)"""
    m, modo = cfg.get("hsmin", 0), cfg.get("hsmodo", "")
    return (m if isinstance(m, int) and 0 <= m < len(HS_MIN) else None), (modo if modo in dict(HS_MODOS) else "")

def hs_calcula(k, m, modo, pos):
    try:
        R = hs_buscar(m, modo, pos)
    except Exception as e:
        log_exc("hotspots: buscar", e)
        R = []
    if HS["pk"] == k:
        HS.update(rk=k, res=R)
        TAP_EV.set()

def hs_resultado(d):
    """La lista de lo elegido; None mientras se busca (en su hilo: la pantalla no espera a la tarjeta SD)."""
    m, modo = hs_elegido()
    k = (m, modo, d.get("system"), HS["ver"])
    if HS["rk"] == k:
        return HS["res"]
    if HS["pk"] != k:
        HS["pk"] = k
        threading.Thread(target=hs_calcula, args=(k, m, modo, tuple(d["starpos"])), daemon=True).start()
    return HS["res"] if HS["rk"] and HS["rk"][:2] == k[:2] else None

def hs_estado(d):
    """(texto grande, texto pequeño) si no hay lista que enseñar. Sin la base, solo si no se ha podido bajar, lo de CDSN y lo tuyo."""
    if not opt_on("hotspots"):
        return "HOTSPOTS está apagado", "se enciende en AJUSTES > OPCIONES > ALERTAS"
    if not (d or {}).get("starpos"):
        return "Todavía no sé dónde estás", "entra en el juego con el sender abierto"
    if HS["base"] or (HS["err"] and not HS["fase"] and (HS["mios"] or HS["cdsn"])):
        return None
    return hs_bajando() or "La base de anillos se baja sola al minuto de arrancar", "13 MB, solo la primera vez"

def hs_bajando():
    if HS["fase"] == "BAJANDO":
        return f"Bajando la base de anillos… {HS['pct']} %"
    if HS["fase"]:
        return "Preparando la base de anillos…"
    return f"No he podido bajar la base: {HS['err']}" if HS["err"] and not HS["base"] else ""

def hs_pie():
    b = HS["base"]
    if not b:
        return hs_bajando()
    f = b["fecha"].split("-")
    return f"Datos: EliteMining, de CMDR ViperDude ({f[2]}/{f[1]}/{f[0]})" + " · CDSN · tus sondas" if len(f) == 3 else "Datos: EliteMining, de CMDR ViperDude"

def hs_fdist(x):
    if x < 0.05:
        return "AQUÍ"
    return (f"{x:.1f}".replace(".", ",") if x < 100 else _miles(round(x))) + " al"

def hs_quita(L, m):
    """(mineral que se enseña, los demás)"""
    return next((x for x in L if x[0] == m), L[0]), [x for x in L if x[0] != (m if m is not None else L[0][0])]

def lv_hotspots(L, area, d, flags, now):
    m, modo = hs_elegido()
    hs, hb, ht = F["small"].get_height(), F["btn"].get_height(), F["tiny"].get_height()
    x0, x1 = area.x + 14, area.right - 14
    def boton(r, txt, clave, accion, on=False, col=ORANGE):
        lit = flash.get(("hs", clave), 0) > now
        pygame.draw.rect(L, WHITE if lit else col if on else BLACK, r, border_radius=8)
        pygame.draw.rect(L, WHITE if lit else col, r, 2, border_radius=8)
        put_fit(L, ("small", "tiny"), txt, r.center, BLACK if lit or on else col, r.w - 10, anchor="center")
        lz_hit(r, *accion)
    g = pygame.Rect(area.x + 6, area.y, area.w - 12, 124)
    for i in range(14):                                    # los 13 minerales y CUALQUIERA
        k = i if i < 13 else None
        boton(lz_grid(g, i, 7, 2, 10), HS_MIN[i][1].upper().replace(" DEL VACÍO", "") if i < 13 else "CUALQUIERA", ("m", i),
              ("hsmin", k), on=m == k)
    y, x = g.bottom + 6, x0 - 4
    for clave, txt in HS_MODOS:
        w = tw_(F["small"], txt) + 34
        boton(pygame.Rect(x, y, w, hs + 14), txt, ("f", clave), ("hsmodo", clave), on=modo == clave, col=BLUE)
        x += w + 10
    pie = area.bottom - ht - 4
    est = hs_estado(d)
    R = None if est else hs_resultado(d)
    if opt_on("hotspots"):
        put(L, F["tiny"], hs_pie(), (x0, pie), DIM, area.w - 330)
    if opt_on("hotspots") and HS["err"] and not HS["base"] and not HS["fase"]:
        w = tw_(F["small"], "PROBAR OTRA VEZ") + 40
        boton(pygame.Rect(x1 - w, pie - hs - 24, w, hs + 14), "PROBAR OTRA VEZ", ("baja",), ("hsbaja",))
    cy = (y + pie) // 2
    if est or R is None or not R:
        t1, t2 = est or (("Buscando…", "") if R is None else ("Ningún anillo con eso", "prueba con otro filtro u otro mineral"))
        put_fit(L, ("btn", "small"), t1, (area.centerx, cy), DIM, area.w - 40, anchor="center")
        put(L, F["small"], t2, (area.centerx, cy + hb + 6), DIM, area.w - 40, anchor="center")
        return
    y0 = y + hs + 22
    rh = hb + hs + 13
    per = max(1, (pie - 4 - y0) // rh)
    pgs = (len(R) + per - 1) // per
    pg = HS["pg"] % pgs
    if pgs > 1:
        w = tw_(F["small"], "MÁS v") + 40
        boton(pygame.Rect(x1 - w, y, w, hs + 14), "MÁS v", ("pag",), ("hspag",))
        put(L, F["small"], f"{pg + 1} / {pgs}", (x1 - w - 14, y + 7), DIM, anchor="topright")
    put(L, F["tiny"], "TOCA UNO PARA COPIARLO", (x1, pie), DIM, 310, anchor="topright")
    for i, (dist, r, c) in enumerate(R[pg * per:(pg + 1) * per]):
        q = pygame.Rect(area.x + 8, y0 + i * rh, area.w - 16, rh - 6)
        lit = flash.get(("hs", ("s", r["sis"], r["an"])), 0) > now
        cop = HS["cop"][0] == r["sis"] and now - HS["cop"][1] < 120
        pygame.draw.rect(L, (60, 40, 10) if lit else (10, 40, 16) if cop else (24, 14, 4), q, border_radius=6)
        pygame.draw.rect(L, GREEN if cop else DIM, q, 1, border_radius=6)
        lz_hit(q, "hscopia", r["sis"], r["an"])
        y1, y2 = q.y + 3, q.y + 4 + hb
        (mm, (n, ov, rs)), otros = hs_quita(hs_orden(r), m)
        put_fit(L, ("btn", "small"), hs_fdist(dist), (x0, y1), YELLOW, 148)
        if r["ls"] is not None:
            put(L, F["small"], f"{_miles(round(r['ls']))} ls", (x0, y2 + hs), DIM, 148, anchor="bottomleft")
        xr = x1
        xr -= put(L, F["btn"], f"{HS_MIN[mm][1].upper()} x{n}", (xr, y1), GREEN if n > 1 else WHITE, 400, anchor="topright") + 14
        for t_, col in reversed(hs_etiqueta(ov, rs)):
            w = tw_(F["tiny"], t_) + 20
            pygame.draw.rect(L, col, (xr - w, y1 + 4, w, ht + 6), border_radius=6)
            put(L, F["tiny"], t_, (xr - w // 2, y1 + 7 + ht // 2), BLACK, anchor="center")
            xr -= w + 8
        put_fit(L, ("btn", "small"), r["sis"].upper(), (x0 + 160, y1), ORANGE, xr - x0 - 172)
        x = x0 + 160
        x += put(L, F["small"], f"ANILLO {r['an']}", (x, y2 + hs), WHITE, 260, anchor="bottomleft") + 14
        for t_, col in ((r["tipo"], BLUE), (r["res"], RES_COL.get(r["res"], ORANGE)),
                        ("TUYO" if r["src"] == "mio" else "", GREEN),
                        ("CDSN" if r["sis"].lower() in HS["casa_l"] else
                         f"a {hs_fdist(c[0])} de {c[1]}" if c else "", AMBAR)):
            if t_ and x < x1 - 420:                        # cerca de CDSN: el nombre del sistema entero, antes que los otros minerales
                x += put(L, F["small"], t_, (x, y2 + hs), col, x1 - (10 if c else 300) - x, anchor="bottomleft") + 14
        t_ = " · ".join(f"{HS_MIN[k][1]} x{v[0]}" + (" OVERLAP" if v[1] else "") + (" RES" if v[2] else "") for k, v in otros)
        if t_ and x1 - x > 150:
            put(L, F["tiny"], "+ " + t_, (x1, y2 + hs - 2), DIM, x1 - x - 10, anchor="bottomright")

LZ_PANEL[240] = lv_hotspots

def _hs_acc(clave, **cambia):
    tap_flash(("hs", clave))
    HS["pg"] = 0
    cfg.update(cambia)
    save_cfg()

def hs_copia(sis, an):
    tap_flash(("hs", ("s", sis, an)))
    HS["cop"] = (sis, time.time())
    ir_send(sis)

def hs_reintenta():
    tap_flash(("hs", ("baja",)))
    HS["sig"] = 0.0
    HS["ev"].set()

LZ_ACC.update(hsmin=lambda acc, X, Y: _hs_acc(("m", 13 if acc[1] is None else acc[1]), hsmin=acc[1]),
              hsmodo=lambda acc, X, Y: _hs_acc(("f", acc[1]), hsmodo=acc[1]),
              hspag=lambda acc, X, Y: (tap_flash(("hs", ("pag",))), HS.update(pg=HS["pg"] + 1)),
              hscopia=lambda acc, X, Y: hs_copia(acc[1], acc[2]), hsbaja=lambda acc, X, Y: hs_reintenta())

# --- la misma pantalla en 480x320: mineral y filtro con un botón cada uno ---
HS_B = {"menos": pygame.Rect(6, TOP + 2, 40, 32), "mas": pygame.Rect(218, TOP + 2, 40, 32),
        "modo": pygame.Rect(264, TOP + 2, 142, 32), "pag": pygame.Rect(412, TOP + 2, 62, 32)}
HS_Y0, HS_RH, HS_PER = TOP + 38, 42, 5

def view_hotspots(surf, d, flags, now):
    m, modo = hs_elegido()
    for k, t_ in (("menos", "<"), ("mas", ">"), ("modo", dict(HS_MODOS)[modo]), ("pag", "MÁS")):
        draw_button(surf, HS_B[k], t_, None, F["small"], lit=flash.get(("hs", k), 0) > now)
    put_fit(surf, ("btn", "small"), HS_MIN[m][1].upper() if m is not None else "CUALQUIERA", (132, TOP + 18), ORANGE, 160, anchor="center")
    est = hs_estado(d)
    R = None if est else hs_resultado(d)
    if est or not R:
        t1, t2 = est or (("Buscando…", "") if R is None else ("Ningún anillo con eso", ""))
        put_fit(surf, ("btn", "small"), t1, (W // 2, 180), DIM, W - 16, anchor="center")
        put(surf, F["small"], t2, (W // 2, 206), DIM, W - 16, anchor="center")
    else:
        pg = HS["pg"] % ((len(R) + HS_PER - 1) // HS_PER)
        for i, (dist, r, c) in enumerate(R[pg * HS_PER:(pg + 1) * HS_PER]):
            y = HS_Y0 + i * HS_RH
            pygame.draw.rect(surf, GREEN if HS["cop"][0] == r["sis"] and now - HS["cop"][1] < 120 else DIM, (4, y, W - 8, HS_RH - 3), 1, border_radius=4)
            (mm, (n, ov, rs)), _ = hs_quita(hs_orden(r), m)
            w = put(surf, F["btn"], f"{HS_MIN[mm][1]} x{n}", (W - 10, y + 2), GREEN if n > 1 else WHITE, 170, anchor="topright")
            put(surf, F["btn"], r["sis"], (10, y + 2), ORANGE, W - 34 - w)
            et = " · ".join(t_ for t_, _ in hs_etiqueta(ov, rs))
            w = put(surf, F["small"], et, (W - 10, y + 22), PURPLE if ov else RED, 200, anchor="topright") if et else 0
            put(surf, F["small"], " · ".join(x for x in (hs_fdist(dist), "anillo " + r["an"], r["tipo"].lower(), r["res"].lower()) if x),
                (10, y + 22), WHITE, W - 34 - w)
    put(surf, F["tiny"], hs_pie(), (8, H - 13), DIM, W - 16)

VIEWS[240] = view_hotspots

def hs_toca(x, y):
    k = next((k for k, r in HS_B.items() if r.inflate(4, 4).collidepoint(x, y)), None)
    m, modo = hs_elegido()
    if k in ("menos", "mas"):
        i = ((13 if m is None else m) + (1 if k == "mas" else -1)) % 14
        _hs_acc(k, hsmin=None if i == 13 else i)
    elif k == "modo":
        ms = [c for c, _ in HS_MODOS]
        _hs_acc(k, hsmodo=ms[(ms.index(modo) + 1) % len(ms)])
    elif k == "pag":
        tap_flash(("hs", k)); HS["pg"] += 1
    elif y >= HS_Y0 and HS["res"]:
        i = (HS["pg"] % ((len(HS["res"]) + HS_PER - 1) // HS_PER)) * HS_PER + (y - HS_Y0) // HS_RH
        if (y - HS_Y0) // HS_RH < HS_PER and i < len(HS["res"]):
            hs_copia(HS["res"][i][1]["sis"], HS["res"][i][1]["an"])

_on_tap_v213 = on_tap

def on_tap(x, y):
    if ui.get("view") == 240 and not ui.get("idle_on") and y >= TOP:
        hs_toca(x, y)
        TAP_EV.set()
        return
    return _on_tap_v213(x, y)

# ---------------------------------------------------------------------------------------------------------------
# MINERÍA (partes 43 y 67): una línea con los hotspots del anillo donde estás
# ---------------------------------------------------------------------------------------------------------------
def hs_linea(L, x, y, w, d, lineas=1):
    """«ANILLO 1 A: PLATINO x5 RES PELIGROSA · ...» en una o varias líneas. Devuelve el alto usado (0 = nada que decir)."""
    a = hs_aqui(d)
    if not a or not opt_on("hotspots"):
        return 0
    f, r = F["small"], hs_info(d)
    alto, xx, yy = f.get_height() + 4, x, y
    an = hs_corta(a, (d or {}).get("system"))
    if not r or not r["min"]:
        put(L, f, f"ANILLO {an}: sin datos, lanza la sonda", (x, y), DIM, w)
        return alto
    xx += put(L, f, f"ANILLO {an}", (xx, yy), DIM, w // 2) + 16
    for m, (n, ov, rs) in hs_orden(r):
        et = hs_etiqueta(ov, rs)
        t_ = f"{HS_MIN[m][1]} x{n}" + "".join(" " + t for t, _ in et)
        ww = tw_(f, t_)
        if xx + ww > x + w:
            if yy + 2 * alto > y + lineas * alto:
                break
            xx, yy = x, yy + alto
        xx += put(L, f, t_, (xx, yy), et[0][1] if et else WHITE, x + w - xx) + 22
    return yy - y + alto

# ---------------------------------------------------------------------------------------------------------------
# Robot
# ---------------------------------------------------------------------------------------------------------------
OIDO_EXTRA += """platino painita diamantes temperatura tritio bromelita monacita musgravita grandidierita alejandrita serendibita benitoita
opalos vacio rodplumsita anillo anillos minar mineral solape cerca""".split()
HS_VACIAS = set("""donde hay cerca cercano cercanos mas un una uno de del el la los las con puedo minar mino encuentro busco buscar
hotspot hotspots overlap overlaps solape solapes doble triple anillo anillos aqui en para que algun alguna me dime robot mineral minerales
buen bueno buena sitio y o al""".split())

def hs_min_en(t):
    """El mineral nombrado en la frase, aunque el oído lo parta o lo cambie un poco («mona cita», «pinita»). None si no hay."""
    j = re.sub(r"[^a-z]", "", t)
    for i, (_, _, tr) in enumerate(HS_MIN):
        if any(x in j for x in tr if x != "ltd"):
            return i
    resto = "".join(w for w in re.findall(r"[a-z]+", t) if w not in HS_VACIAS)
    if len(resto) < 5:
        return None
    s, i = max((_dl.SequenceMatcher(None, resto, re.sub(r"[^a-z]", "", _norm(n.split()[0]))).ratio(), i)
               for i, (_, n, _) in enumerate(HS_MIN))
    return i if s >= 0.8 else None

def hs_dice(r, m):
    """«5 hotspots con RES peligrosa»"""
    n, ov, rs = r["min"][m]
    return f"{n} hotspot{'s' if n > 1 else ''}{hs_con(ov, rs)}"

def hs_lugar(dist, r):
    return f"anillo {r['an']} de {r['sis']}" + (", aquí mismo" if dist < 0.05 else f", a {hs_fdist(dist)}")

def r_hotspots(d, now, t):
    if not opt_on("hotspots"):
        return "Los hotspots están apagados en ALERTAS"
    m, ov = hs_min_en(t), _hay(t, "overlap", "solape")
    if m is None:
        r = hs_info(d)
        if r and r["min"]:
            return f"Anillo {r['an']}: " + ", ".join(f"{HS_MIN[k][1].lower()} {hs_dice(r, k)}" for k, _ in hs_orden(r))
        return "No sé qué tiene este anillo, lanza la sonda" if hs_aqui(d) else "¿De qué mineral? Por ejemplo: dónde hay platino cerca"
    if not d.get("starpos"):
        return "No sé dónde estamos. Entra en el juego con el sender abierto"
    R = hs_buscar(m, "ov" if ov else "", tuple(d["starpos"]), 1)
    nom = HS_MIN[m][1].replace(" BT", " de baja temperatura")
    if not R:
        return hs_bajando() if not HS["base"] and hs_bajando() else f"No conozco ningún {'overlap de ' + nom.lower() if ov else 'anillo con ' + nom.lower()}"
    dist, r, _ = R[0]
    out = f"{nom}: {hs_lugar(dist, r)}, {hs_dice(r, m)}"
    if not ov and not r["min"][m][1]:
        O = hs_buscar(m, "ov", tuple(d["starpos"]), 1)
        if O:
            out += f". Con overlap: {hs_lugar(O[0][0], O[0][1])}"
    return out

PREG_V1110.insert(0, (lambda t: not _hay(t, "vend", "compr", "pagan", "precio") and
                      (_hay(t, "hotspot", "overlap", "solape", "jotspot", "que hay en este anillo", "que tiene este anillo") or
                       (_hay(t, "donde", "anillo") and _hay(t, "hay", "minar", "mino", "encuentro", "busco", "con") and hs_min_en(t) is not None)),
                      r_hotspots))

def r_ayuda(d, now):
    return ("Pregúntame por combustible, ruta, tick, facción, dinero, misiones, carga, ingenieros, permisos, mercancías raras, "
            "dónde hay platino, construcción o versiones. Y dame órdenes: tren, luces, pips a motores, siguiente sistema, salto")

OIDO_PREG[:] = [(p, r_ayuda if fn.__name__ == "r_ayuda" else fn) for p, fn in OIDO_PREG]

threading.Thread(target=hs_loop, daemon=True, name="hotspots").start()

CHANGES.append(("2.13", "HOTSPOTS en 10 MINERÍA: eliges un mineral y salen los anillos más cercanos, con OVERLAPS y zonas RES (tocar = copiar el sistema); al llegar a un anillo dice sus hotspots sin lanzar sondas (también en MINERÍA y YACIMIENTOS); robot: «¿dónde hay platino cerca?». Datos de EliteMining (CMDR ViperDude), CDSN y tus sondas"))
PANEL_VER = "v2.13 · 26/12/2026 22:33"
