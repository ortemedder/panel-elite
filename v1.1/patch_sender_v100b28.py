#!/usr/bin/env python3
# Sender v1.0 beta 28 (desde la beta 27), para el panel v2.12 (pantalla AUTOSALTO):
# - POR QUÉ SE HA PARADO: lee autosalto_fin.json (autosalto v2.0 beta 150 o más nuevo) y lo manda al panel. Guarda
#   además un historial en autosalto_paradas.csv, junto al sender.
# - LO QUE FALTA DE TODA LA RUTA: saltos y tiempo hasta el destino final (antes solo se sabía lo del tramo).
# - BUSCA SOLO LA CARPETA DEL AUTOSALTO (AUTOSALTO_PY vale si existe; si hay varias copias, la última que se ha usado).
# - PONE LA IP DE LA PI EN EL AUTOSALTO (IP_PANEL de su mis_ajustes.json, copia en mis_ajustes.json.bak), así vale en el
#   pueblo y en Madrid. Solo cuando el panel ha contestado.
# - INICIAR usa las casillas del lanzador (neutrones, reparar...) si el autosalto las guarda en autosalto_arranque.json
#   (v2.0 beta 156). Si no, arranca como antes y lo dice en el REGISTRO.
# Uso:  python patch_sender_v100b28.py elite_sender.py   (deja una copia elite_sender.py.bak100b27)
import os, re, shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8-sig").read()             # -sig: por si se guardó con PowerShell o el Bloc de notas
if "\u00c3" in s:
    sys.exit("Los acentos de este elite_sender.py están rotos (se guardó con otra codificación).\n"
             "No lo he tocado: copia el elite_sender.py completo de tu carpeta del zip (pc_ortem o pc_korzo).")
if 'SENDER_VER = "v1.0b28"' in s:
    print("El sender ya era el v1.0b28"); sys.exit()
if 'SENDER_VER = "v1.0b27"' not in s:
    sys.exit("Este parche es para el sender v1.0b27 (aplica antes patch_sender_v100b27.py)")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70] + "  (no he cambiado nada)")
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b27"', 'SENDER_VER = "v1.0b28"')

# ---- buscar el autosalto, ponerle la IP y arrancarlo con sus casillas ----
rep('''autosalto_proc = [None]
''', r'''autosalto_proc = [None]

# ---- v1.0b28: el autosalto se busca solo, se le pone la IP de la Pi y se arranca con las casillas del lanzador ----
AS28 = {"buscado": 0.0, "firma": None, "dicho": None}
ASC = {"firma": None, "v": {}}                   # ajustes del autosalto (autosalto.py + mis_ajustes.json)

def _as_bases():
    """Dónde se buscan carpetas «autosalto»: los discos fijos, junto al sender y las carpetas de siempre del usuario."""
    casa = os.path.expanduser("~")
    out = [os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE)), HERE, casa]
    out += [os.path.join(casa, *p) for p in (("Desktop",), ("Documents",), ("Downloads",), ("OneDrive", "Desktop"),
                                             ("OneDrive", "Escritorio"), ("OneDrive", "Documentos"))]
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            m = k.GetLogicalDrives()
            out += [f"{chr(65 + i)}:\\" for i in range(26) if m >> i & 1 and k.GetDriveTypeW(f"{chr(65 + i)}:\\") == 3]
        except Exception:
            out += [f"{c}:\\" for c in "CDEF" if os.path.isdir(f"{c}:\\")]
    return list(dict.fromkeys(os.path.normpath(b) for b in out))

def _as_carpetas(base):
    try:
        with os.scandir(base) as it:
            return [e.path for e in it if "autosalto" in e.name.lower() and e.is_dir()]
    except OSError:
        return []

def _as_uso(py):
    """Cuándo se usó ese autosalto por última vez: (última señal de uso, fecha del programa)."""
    d = os.path.dirname(py)
    def t(n):
        try:
            return os.path.getmtime(os.path.join(d, n))
        except OSError:
            return 0.0
    return max(t("autosalto_activo.json"), t("autosalto_fin.json"), t("registro_saltos.csv")), t("autosalto.py")

def as_busca():
    """Deja en AUTOSALTO_PY el autosalto de este PC. Si hay varias copias, la que se ha usado la última."""
    global AUTOSALTO_PY
    AS28["buscado"] = time.time()
    hay = [AUTOSALTO_PY] if os.path.isfile(AUTOSALTO_PY) else []
    for b in _as_bases():
        for c in _as_carpetas(b):
            for d in [c] + _as_carpetas(c):              # también la carpeta dentro de la carpeta de un zip
                py = os.path.join(d, "autosalto.py")
                if os.path.isfile(py) and not any(os.path.normcase(py) == os.path.normcase(h) for h in hay):
                    hay.append(py)
    if not hay:
        return False
    mejor = max(hay, key=_as_uso)
    if mejor != AUTOSALTO_PY or AS28["dicho"] != mejor:
        AS28["dicho"] = mejor
        AUTOSALTO_PY = mejor
        print(time.strftime("%H:%M:%S"), "AUTOSALTO en", os.path.dirname(mejor), as_cfg(os.path.dirname(mejor)).get("VERSION", ""),
              f"(hay {len(hay)} copias: uso la última que has usado)" if len(hay) > 1 else "", flush=True)
    return True

def as_cfg(dirp):
    """Ajustes del autosalto que interesan aquí: los de autosalto.py y, por encima, los de mis_ajustes.json."""
    import ast, re
    firma = [dirp]
    for n in ("autosalto.py", "mis_ajustes.json"):
        try:
            st_ = os.stat(os.path.join(dirp, n))
            firma.append((st_.st_mtime_ns, st_.st_size))
        except OSError:
            firma.append(None)
    if firma == ASC["firma"]:
        return ASC["v"]
    v = {}
    try:
        with open(os.path.join(dirp, "autosalto.py"), encoding="utf-8", errors="replace") as f:
            txt = f.read()
        for k in ("VERSION", "IP_PANEL", "PANEL", "REPOSTAR", "REPOSTAR_SI", "REPOSTAR_SPANSH"):
            m = re.search(rf"^{k}[ \t]*=[ \t]*([^#\r\n]+)", txt, re.M)
            if m:
                try:
                    v[k] = ast.literal_eval(m.group(1).strip())
                except (ValueError, SyntaxError):
                    pass
    except OSError:
        pass
    mio = _asv_json(os.path.join(dirp, "mis_ajustes.json"))
    if isinstance(mio, dict):
        v.update({k: x for k, x in mio.items() if k in v})
    ASC["firma"], ASC["v"] = firma, v
    return v

def as_activo():
    """True si el autosalto está en marcha en este PC (escribe autosalto_activo.json cada segundo)."""
    try:
        return time.time() - os.path.getmtime(os.path.join(os.path.dirname(AUTOSALTO_PY), "autosalto_activo.json")) < 5
    except OSError:
        return False

def as_ip():
    """IP_PANEL del autosalto = la Pi a la que manda este sender. Se escribe en su mis_ajustes.json (lo lee al arrancar)."""
    ip, d = PI_IP, os.path.dirname(AUTOSALTO_PY)
    f = os.path.join(d, "mis_ajustes.json")
    if not ip or not os.path.isfile(AUTOSALTO_PY) or not panel_contesta(time.time()):
        return                                           # hasta que el panel no conteste, esa IP no es segura
    try:
        st_ = os.stat(f)
        firma = (ip, f, st_.st_mtime_ns, st_.st_size)
    except OSError:
        firma = (ip, f, None)
    if firma == AS28["firma"]:
        return
    v = as_cfg(d)
    ahora = v.get("IP_PANEL")
    if "IP_PANEL" not in v or ahora == ip or not str(ahora).replace(".", "").isdigit():
        AS28["firma"] = firma                            # ya la tiene, o es de otra versión que lo hace de otra forma
        return
    txt = ""
    try:
        if firma[2] is not None:
            with open(f, encoding="utf-8") as fh:
                txt = fh.read()
        j = json.loads(txt) if txt.strip() else {}
        if not isinstance(j, dict):
            raise ValueError("no es una lista de ajustes")
    except (OSError, ValueError) as e:
        AS28["firma"] = firma
        autosalto_msg(f"no puedo leer mis_ajustes.json ({str(e)[:50]}): pon IP_PANEL {ip} en el lanzador, Mis datos")
        return
    j["IP_PANEL"] = ip
    try:
        if txt:
            with open(f + ".bak", "w", encoding="utf-8") as fh:
                fh.write(txt)
        with open(f + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(j, fh, ensure_ascii=False, indent=2 if "\n" in txt.strip() else None)
        os.replace(f + ".tmp", f)
    except OSError as e:
        print("AUTOSALTO: no puedo escribir mis_ajustes.json:", e, flush=True)
        return                                           # lo tendrá abierto el lanzador: a la próxima vuelta
    autosalto_msg(f"IP del panel puesta en el autosalto: {ip} (antes {ahora})"
                  + (": ciérralo y ábrelo para que valga" if as_activo() else ""))

def as_casillas():
    """(python, opciones) con las que el lanzador lo arrancó la última vez; opciones = None si no las guarda."""
    j = _asv_json(os.path.join(os.path.dirname(AUTOSALTO_PY), "autosalto_arranque.json"))
    j = j if isinstance(j, dict) else {}
    a = j.get("args")
    if not isinstance(a, list):
        return sys.executable, None
    no = ("--panel", "--reanudar", "--calibrar", "--modulos", "--crear-binds", "--reparar-ya", "--ecs-prueba")
    a = [str(x) for x in a if str(x) not in no and not str(x).startswith("--prueba")]
    exe = str(j.get("exe") or "")
    base = os.path.basename(exe.replace("\\", "/")).lower()
    if base.startswith("pythonw"):                       # con ventana, para poder leer un error al arrancar
        exe = exe[:-len(base)] + "python" + base[7:]
    if not base.startswith("python") or not os.path.isfile(exe):
        exe = sys.executable
    return exe, a

def as_vigila():
    """Hilo: busca el autosalto al arrancar (y cada media hora si no está en marcha: puede haber una copia más nueva en
    otra carpeta) y mantiene su IP_PANEL al día."""
    while True:
        try:
            if not AS28["buscado"] or (time.time() - AS28["buscado"] > 1800 and not as_activo()):
                as_busca()
            as_ip()
        except Exception as e:
            print("AUTOSALTO:", type(e).__name__, e, flush=True)
        time.sleep(5)
''')
rep('''        if not os.path.isfile(AUTOSALTO_PY):
            autosalto_msg("no encuentro " + AUTOSALTO_PY + " (cambia AUTOSALTO_PY en elite_sender.py)"); return
        try:
''', '''        if not os.path.isfile(AUTOSALTO_PY) and not as_busca():
            autosalto_msg("no encuentro la carpeta del autosalto (pon su ruta en AUTOSALTO_PY, en elite_sender.py)"); return
        as_ip()
        exe, casillas = as_casillas()
        try:
''')
rep('''subprocess.Popen(["cmd", "/c", sys.executable, AUTOSALTO_PY, "--panel", "||", "pause"],''',
    '''subprocess.Popen(["cmd", "/c", exe, AUTOSALTO_PY, *(casillas or []), "--panel", "||", "pause"],''')
rep('''            autosalto_msg("arrancando el autosalto...")
''', '''            autosalto_msg("arrancando SIN las casillas del lanzador (neutrones, reparar...): hace falta la beta 156"
                          if casillas is None else "arrancando como el lanzador: " + (" ".join(casillas) or "sin casillas"))
''')

# ---- lo que falta de toda la ruta, por qué se paró y el umbral de repostaje ----
rep('''ASV_ARCH = ("registro_saltos.csv", "ruta_spansh.csv", "spansh_progreso.json", "viaje_fin.json", "ruta_id.json")
''', '''ASV_ARCH = ("registro_saltos.csv", "ruta_spansh.csv", "spansh_progreso.json", "viaje_fin.json", "ruta_id.json",
            "autosalto_fin.json", "autosalto.py", "mis_ajustes.json")
''')
rep('''def _asv_resumen(filas):
''', r'''# ---- v1.0b28 ----
def _asv_puntos(dirp):
    """Por cada punto de la ruta de Spansh: (es de neutrones, saltos para llegar a él); None lo que no traiga el CSV."""
    import csv
    try:
        with open(os.path.join(dirp, "ruta_spansh.csv"), encoding="utf-8-sig", newline="") as f:
            filas = [x for x in csv.reader(f) if x and x[0].strip()]
    except OSError:
        return []
    cab = [c.strip().lower() for c in filas[0]] if filas and filas[0][0].strip().lower() in ("system name", "sistema") else []
    col = lambda n: cab.index(n) if n in cab else None
    cn, cs = col("neutron star"), col("jumps")
    out = []
    for x in filas[1 if cab else 0:]:
        n = x[cn].strip().lower() in ("yes", "true", "1", "si", "sí") if cn is not None and cn < len(x) else None
        k = _asv_num(x[cs], int) if cs is not None and cs < len(x) else None
        out.append((n, k))
    return out

def _asv_media(filas, rut, sob):
    """Segundos que tarda un salto con (o sin) sobrecarga: la media de esta ruta, que pesa más cuantos más saltos lleve,
    con la de los últimos 150. Tope de 600 s por salto, para que una pausa no la estropee."""
    m = lambda L: sum(min(f["seg"], 600) for f in L) / len(L)
    g = [f for f in filas if f["s"] == sob and f["seg"]][-150:]
    a = [f for f in rut if f["s"] == sob and f["seg"]]
    if not g:
        return 170.0 if sob else 65.0
    w = len(a) / (len(a) + 20.0)
    return (w * m(a) if a else 0.0) + (1 - w) * m(g)

def _asv_llegada(f):
    """Epoch del salto apuntado en el registro (la fecha es la del comienzo del viaje; de madrugada, la del día siguiente)."""
    try:
        t = time.mktime(time.strptime(f["viaje"][:10] + " " + f["hora"], "%Y-%m-%d %H:%M:%S"))
        return t + 86400 if f["hora"][:5] < f["viaje"][11:16] else t
    except (ValueError, KeyError, OverflowError):
        return None

def _asv_falta(dirp, filas, rut, sp, i):
    """Lo que falta de TODA la ruta: {n: saltos, s: segundos desde que se llegó aquí, u: lo que suele durar el salto de
    ahora, l: cuándo se llegó aquí}. Los saltos que salen de una N (con sobrecarga) tardan casi el triple y se cuentan
    aparte. Con los 1.020 saltos de Ortem, un 11 % de error medio."""
    ra, aqui = route_ahead(), (info.get("system") or "").strip().lower()
    ult = filas[-1] if filas and filas[-1]["sis"].strip().lower() == aqui else None
    en_n = ((ult["est"] if ult else cur_star[0]) or "")[:1] == "N"
    usa = any(f["s"] for f in (rut or filas[-60:]))          # ¿va cargando en las estrellas de neutrones?
    if sp:
        if i + 1 >= len(sp):
            return {"n": 0, "s": 0, "u": 0, "l": None}
        pt = _asv_puntos(dirp)
        if len(pt) != len(sp):
            pt = [(None, None)] * len(sp)
        usa = usa or any(p[0] for p in pt)
        nom, sig = [x[0].strip().lower() for x in ra], sp[i + 1].strip().lower()
        n = nom.index(sig) + 1 if sig in nom else max(1, pt[i + 1][1] or 1)    # el tramo de ahora: lo que diga el juego
        sob = 1 if en_n else 0
        for k in range(i + 1, len(sp) - 1):
            n += max(1, pt[k + 1][1] or 1)
            sob += 1 if pt[k][0] is not False else 0         # sin esa columna: casi todos los puntos son de neutrones
    else:
        n = len(ra)
        sob = sum(1 for _, c in ra[:-1] if (c or "")[:1] == "N") + (1 if en_n and n else 0)
    sob = min(sob, n) if usa else 0
    ms, mn = _asv_media(filas, rut, True), _asv_media(filas, rut, False)
    return {"n": n, "s": int(sob * ms + (n - sob) * mn), "u": int(ms if en_n and usa else mn) if n else 0,
            "l": _asv_llegada(ult) if ult else None}

PARADAS_F = os.path.join(HERE, "autosalto_paradas.csv")      # historial de paradas (fecha;tipo;motivo;sistema;saltos;ruta;t)
PARADA = {"t": None, "sis": ""}

def _asv_par(dirp, filas, via):
    """Cómo acabó el autosalto: {t, tipo: destino | parado | problema, mot, sis} (autosalto_fin.json, beta 150 o más; lo
    borra él mismo al arrancar). La primera vez que se ve, se apunta en el historial."""
    j = _asv_json(os.path.join(dirp, "autosalto_fin.json"))
    if not isinstance(j, dict) or j.get("tipo") not in ("destino", "parado", "problema"):
        return None
    t = _asv_num(j.get("t")) or 0.0
    mot = " ".join(str(j.get("motivo") or "").split())[:120]
    if t != PARADA["t"]:
        if PARADA["t"] is None:                              # sender recién abierto: ¿estaba ya apuntada?
            try:
                with open(PARADAS_F, encoding="utf-8") as f:
                    u = f.read().rstrip("\n").split("\n")[-1].split(";")
                if len(u) >= 7 and abs((_asv_num(u[-1]) or 0) - t) < 1:
                    PARADA.update(t=t, sis=u[3])
            except OSError:
                pass
        if t != PARADA["t"]:
            sis = info.get("system") if LIVE[0] and time.time() - t < 300 else ""
            PARADA.update(t=t, sis=sis or (filas[-1]["sis"] if filas else ""))
            try:
                nuevo = not os.path.exists(PARADAS_F)
                with open(PARADAS_F, "a", encoding="utf-8") as f:
                    if nuevo:
                        f.write("fecha;tipo;motivo;sistema;saltos;ruta;t\n")
                    f.write(";".join([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), j["tipo"], mot.replace(";", ","),
                                      PARADA["sis"], str(len(via)), (filas[-1]["ruta"] if filas else "").replace(";", ","),
                                      f"{t:.0f}"]) + "\n")
            except OSError as e:
                print("AUTOSALTO: no puedo escribir autosalto_paradas.csv:", e, flush=True)
    return {"t": t, "tipo": j["tipo"], "mot": mot, "sis": PARADA["sis"]}

def _asv_cfg(dirp, sp):
    """Por debajo de qué % de combustible reposta (0 = no reposta): es donde el panel pone el anillo verde."""
    v = as_cfg(dirp)
    si = [_asv_num(v.get("REPOSTAR_SI"))] + ([_asv_num(v.get("REPOSTAR_SPANSH"))] if sp else [])
    si = [x for x in si if x is not None]
    return {"ver": str(v.get("VERSION") or ""), "rep": 0 if v.get("REPOSTAR") is False else max(si) if si else None}

def _asv_resumen(filas):
''')
rep('''        elif filas and filas[-1]["sis"].strip().lower() in bajas:
            i = bajas.index(filas[-1]["sis"].strip().lower())
''', '''        else:                                                # el último punto de la ruta por el que ha pasado
            i = next((bajas.index(f["sis"].strip().lower()) for f in reversed(filas[-60:])
                      if f["sis"].strip().lower() in bajas), 0)
''')
rep('''    fin = _asv_json(os.path.join(dirp, "viaje_fin.json"))
''', '''    if ruta:
        ruta["falta"] = _asv_falta(dirp, filas, rut, sp, i)
    fin = _asv_json(os.path.join(dirp, "viaje_fin.json"))
''')
rep('''    return {"t": time.time(), "ruta": ruta, "rid": rid,
''', '''    return {"t": time.time(), "ruta": ruta, "rid": rid, "par": _asv_par(dirp, filas, via), "cfg": _asv_cfg(dirp, sp),
''')
rep('''    firma = [info.get("system"), len(route), route[-1][0] if route else None]
''', '''    firma = [dirp, info.get("system"), cur_star[0], len(route), route[-1][0] if route else None]
''')
rep('''edmc_check("inicio")
threading''', '''edmc_check("inicio")
threading.Thread(target=as_vigila, daemon=True).start()
threading''')
compile(s, P, "exec")
shutil.copy(P, P + ".bak100b27")
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b28 (copia en", P + ".bak100b27)")
