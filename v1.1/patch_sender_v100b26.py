#!/usr/bin/env python3
# Sender v1.0 beta 26 (desde la beta 25), para el panel v2.11 «AUTOSALTO: viajes y rutas»:
# - Lee los mismos archivos que la pestaña VIAJE del lanzador del autosalto (en la carpeta de AUTOSALTO_PY):
#   registro_saltos.csv, ruta_spansh.csv, spansh_progreso.json, viaje_fin.json y ruta_id.json.
#   Igual que el lanzador: cada 3 s y solo si ha cambiado algo (archivos, sistema o ruta del juego), aunque el
#   autosalto no esté en marcha. Lo manda a la Pi en «asviaje» (dato pesado: solo cuando cambia).
# - autosalto.py no cambia.
# Uso:  python patch_sender_v100b26.py elite_sender.py   (deja una copia elite_sender.py.bak100b25)
import shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8").read()
if 'SENDER_VER = "v1.0b26"' in s:
    sys.exit("Ya estaba aplicado")
if 'SENDER_VER = "v1.0b25"' not in s:
    sys.exit("Este parche es para el sender v1.0b25 (aplica antes patch_sender_v100b25.py)")
shutil.copy(P, P + ".bak100b25")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70])
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b25"', 'SENDER_VER = "v1.0b26"')
rep('"naves", "viajes", "sysbio")', '"naves", "viajes", "sysbio", "asviaje")')
rep('"naves": naves_pkt(), ', '"naves": naves_pkt(), "asviaje": asv_pkt(), ')
rep('''# ---------- v0.87: EDSM con reintentos''', r'''# ---------- v1.0b26: VIAJES Y RUTAS del autosalto (lo mismo que la pestaña VIAJE del lanzador) ----------
ASV_ARCH = ("registro_saltos.csv", "ruta_spansh.csv", "spansh_progreso.json", "viaje_fin.json", "ruta_id.json")
ASV_FILAS = 30                                   # saltos que van a la Pi (los más nuevos) en cada modo
ASV = {"t": 0.0, "firma": None, "pkt": None}

def _asv_json(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def _asv_num(x, tipo=float):
    try:
        return tipo(float(str(x).replace(",", ".")))
    except (TypeError, ValueError):
        return None

def _asv_spansh(dirp):
    import csv
    try:
        with open(os.path.join(dirp, "ruta_spansh.csv"), encoding="utf-8-sig", newline="") as f:
            filas = [x for x in csv.reader(f) if x and x[0].strip()]
    except OSError:
        return []
    return [x[0].strip() for x in filas if x[0].strip().lower() not in ("system name", "sistema")]

def _asv_resumen(filas):
    if not filas:
        return None
    seg = sum(f["seg"] or 0 for f in filas)
    al = sum(f["al"] or 0 for f in filas)
    con = [f["con"] for f in filas if f["con"] is not None]
    return {"n": len(filas), "al": round(al, 1), "seg": int(seg), "inicio": filas[0]["viaje"],
            "ses": len(dict.fromkeys(f["viaje"] for f in filas)),
            "tps": round(sum(con) / len(con), 2) if con else None,
            "rep": sum(1 for f in filas if f["r"]), "sob": sum(1 for f in filas if f["s"]),
            "fal": sum(1 for f in filas if f["f"]), "repd": sum(f["repd"] or 0 for f in filas),
            "ult": [filas[-1]["hora"], filas[-1]["sis"]]}

def _asv_lista(filas):
    return [[f["viaje"], f["hora"], f["sis"], f["est"], f["al"], f["seg"], f["comb"],
             1 if f["r"] else 0, 1 if f["s"] else 0, 1 if f["f"] else 0] for f in filas[-ASV_FILAS:]]

def asv_calcular(dirp):
    import csv
    filas = []
    try:
        with open(os.path.join(dirp, "registro_saltos.csv"), encoding="utf-8", newline="") as f:
            rr = list(csv.reader(f, delimiter=";"))
        cab = rr[0] if rr else []
        for x in rr[1:]:
            g = dict(zip(cab, x))
            if not g.get("sistema"):
                continue
            filas.append({"viaje": g.get("viaje") or "", "hora": g.get("hora") or "", "sis": g.get("sistema") or "?",
                          "est": g.get("estrella") or "", "al": _asv_num(g.get("al")), "seg": _asv_num(g.get("segundos"), int),
                          "comb": _asv_num(g.get("combustible"), int), "r": g.get("repostado") == "si",
                          "s": g.get("sobrecarga") == "si", "f": g.get("fallo") == "si",
                          "con": _asv_num(g.get("consumo")), "repd": _asv_num(g.get("reparados"), int),
                          "ruta": g.get("ruta") or ""})
    except (OSError, IndexError):
        pass
    # ruta: la de Spansh si hay CSV; si no, la trazada en el juego (como el lanzador)
    sp = _asv_spansh(dirp)
    aqui = info.get("system") or ""
    if sp:
        nombres, fuente = sp, "Spansh"
    else:
        nombres, fuente = [n for n, _ in route], "juego"
    bajas = [n.strip().lower() for n in nombres]
    i, desvio = 0, False
    if aqui.strip().lower() in bajas:
        i = bajas.index(aqui.strip().lower())
    elif sp:
        ult = (_asv_json(os.path.join(dirp, "spansh_progreso.json")).get("ultimo") or "").strip().lower()
        if ult in bajas:
            i, desvio = bajas.index(ult), True
        elif filas and filas[-1]["sis"].strip().lower() in bajas:
            i = bajas.index(filas[-1]["sis"].strip().lower())
    ruta = None
    if len(nombres) >= 2:
        ruta = {"src": fuente, "n": len(nombres) - 1, "h": i, "ahora": aqui or nombres[i], "desvio": desvio,
                "sig": nombres[i + 1] if i + 1 < len(nombres) else None, "dest": nombres[-1]}
    # nombre de la ruta en curso (como ruta_id() del autosalto)
    rid = ""
    if sp:
        rid = _asv_json(os.path.join(dirp, "ruta_id.json")).get("id") or f"{sp[0]} -> {sp[-1]}"
    elif route:
        rid = "juego -> " + route[-1][0]
    if rid and not any(f["ruta"] == rid for f in filas) and filas and filas[-1]["ruta"]:
        rid = filas[-1]["ruta"]
    via = [f for f in filas if filas and f["viaje"] == filas[-1]["viaje"]]
    rut = [f for f in filas if rid and f["ruta"] == rid]
    fin = _asv_json(os.path.join(dirp, "viaje_fin.json"))
    terminado = bool(via and fin.get("viaje") == via[-1]["viaje"])
    return {"t": time.time(), "ruta": ruta, "rid": rid,
            "fin": {"dest": fin.get("destino"), "hora": fin.get("hora"), "seg": fin.get("segundos")} if terminado else None,
            "viaje": {"res": _asv_resumen(via), "filas": _asv_lista(via)},
            "toda": {"res": _asv_resumen(rut), "filas": _asv_lista(rut)}}

def asv_pkt():
    """Cada 3 s: si cambia algún archivo, el sistema o la ruta del juego, lo vuelve a calcular (como el lanzador)."""
    now = time.time()
    if now - ASV["t"] < 3:
        return ASV["pkt"]
    ASV["t"] = now
    dirp = os.path.dirname(AUTOSALTO_PY)
    firma = [info.get("system"), len(route), route[-1][0] if route else None]
    for n in ASV_ARCH:
        try:
            st_ = os.stat(os.path.join(dirp, n))
            firma.append((st_.st_mtime_ns, st_.st_size))
        except OSError:
            firma.append(None)
    if firma != ASV["firma"]:
        ASV["firma"] = firma
        try:
            ASV["pkt"] = asv_calcular(dirp) if os.path.isdir(dirp) else None
        except Exception as e:
            print("VIAJES DEL AUTOSALTO: no se pudo leer:", e, flush=True)
    return ASV["pkt"]


# ---------- v0.87: EDSM con reintentos''')
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b26 (copia en", P + ".bak100b25)")
