#!/usr/bin/env python3
# Sender v1.0 beta 27 (desde la beta 26), para el panel v2.11b:
# - DICE POR QUÉ NO ENVÍA: no encuentra la carpeta del juego, el juego aún no ha escrito datos, no hay red, no
#   encuentra el panel o un error. Antes se callaba y la ventana se quedaba en «Enviando a ...».
# - control_sender.pyw pone ENVIANDO solo si los datos están saliendo de verdad; si no, SIN ENVIAR y el motivo.
#   (El sender lo escribe cada pocos segundos en sender_estado.json, en su carpeta.)
# - PI_IP = "AUTO" (Ortem): empieza por la IP conocida de la Pi que sea de la red de este PC (PI_CASAS: pueblo y Madrid)
#   y, si la Pi se anuncia con otra, se cambia sola. Con una IP fija sigue como siempre (KORZO no cambia).
# - Si no hay red al arrancar, el sender ya no se cierra: espera y sigue.
# Uso:  python patch_sender_v100b27.py elite_sender.py   (deja una copia elite_sender.py.bak100b26)
#       Si al lado está control_sender.pyw, también lo actualiza (copia control_sender.pyw.bak100b26).
import os, re, shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8-sig").read()             # -sig: por si se guardó con PowerShell o el Bloc de notas
if "\u00c3" in s:
    sys.exit("Los acentos de este elite_sender.py están rotos (se guardó con otra codificación).\n"
             "No lo he tocado: copia el elite_sender.py completo de tu carpeta del zip (pc_ortem o pc_korzo).")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70] + "  (no he cambiado nada)")
    s = s.replace(old, new)

def sender():
    global s
    if 'SENDER_VER = "v1.0b27"' in s:
        print("El sender ya era el v1.0b27"); return
    if 'SENDER_VER = "v1.0b26"' not in s:
        sys.exit("Este parche es para el sender v1.0b26 (aplica antes patch_sender_v100b26.py)")
    rep('SENDER_VER = "v1.0b26"', 'SENDER_VER = "v1.0b27"')

    # ---- la IP de la Pi ----
    m = re.search(r'^PI_IP = "([^"\n]*)"[^\n]*\n', s, re.M)
    if not m:
        sys.exit("No encuentro la línea PI_IP (no he cambiado nada)")
    ip = m.group(1).strip()
    if "KORZO" in m.group(0) or ip == "192.168.1.151":
        linea, casas = m.group(0), [ip]
    else:
        linea = 'PI_IP = "AUTO"           # AUTO = busca la Pi sola; para fijarla, su IP entre comillas: "192.168.1.183"\n'
        casas = [ip] if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", ip) else []
        casas += [x for x in ("192.168.1.183", "192.168.0.94") if x not in casas]
    s = s.replace(m.group(0), linea + "PI_CASAS = [" + ", ".join(f'"{x}"' for x in casas) + "]"
                  + "   # IPs conocidas de la Pi: con AUTO empieza por la que sea de la red de este PC\n", 1)

    # ---- enviar sin tirar el sender si falla la red ----
    rep('''def send(obj):
    if not PI_IP:''', '''# ---- v1.0b27: se apunta si el envío ha salido; un fallo de red ya no se calla ni cierra el sender ----
ENVIO = {"ok": 0.0, "red": None}                             # hora del último envío que salió / error de red si lo hay

def manda(data):
    try:
        sock.sendto(data, (PI_IP, PORT))
    except OSError as e:
        ENVIO["red"] = e
        return False
    ENVIO["ok"], ENVIO["red"] = time.time(), None
    return True

def send(obj):
    if not PI_IP:''')
    rep('''    if len(data) < 60000:
        sock.sendto(data, (PI_IP, PORT))
    elif "Flags" in obj:''', '''    if len(data) < 60000:
        manda(data)
    elif "Flags" in obj:''')
    rep('''            try:
                sock.sendto(data, (PI_IP, PORT))
            except OSError as e:
                print("Error enviando:", e, flush=True)
''', '''            manda(data)
''')
    rep('''                if len(data) < 60000:
                    sock.sendto(data, (PI_IP, PORT))
''', '''                if len(data) < 60000:
                    manda(data)
''')

    # ---- encontrar el panel ----
    a = s.index("# ---- v1.0b18: autodescubrimiento del panel")
    fin = "threading.Thread(target=hola_loop, daemon=True).start()\n"
    b = s.index(fin, a) + len(fin)
    s = s[:a] + r'''# ---- v1.0b18 y b27: encontrar el panel (la Pi se anuncia en la red cada 5 s por UDP 5007) ----
HOLA_PORT, HOLA_T0 = 5007, time.time()
PI_AUTO = PI_IP.strip().upper() in ("", "AUTO")
if PI_AUTO:
    PI_IP = ""
PANELES = {}                                                 # ip -> (hora, versión, cmdr)

def mi_ip_hacia(ip):
    """La IP con la que este PC sale hacia esa otra (no manda nada)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect((ip, PORT))
            return so.getsockname()[0]
    except OSError:
        return ""

def misma_red(ip):
    return mi_ip_hacia(ip).rsplit(".", 1)[0] == ip.rsplit(".", 1)[0]

def pi_conocida(now):
    """AUTO y aún sin panel: la IP conocida de la Pi que sea de esta red; a los 10 s sin noticias, la primera."""
    global PI_IP
    if PI_IP or not PI_AUTO:
        return
    PI_IP = next((x for x in PI_CASAS if misma_red(x)), "") or (PI_CASAS[0] if PI_CASAS and now - HOLA_T0 > 10 else "")

def panel_elige(now):
    """A qué panel se manda, con los que se han anunciado en el último minuto.
    IP fija: solo cambia si ese panel se anunciaba y lleva 60 s callado (igual que en la b18).
    AUTO: el de tu comandante. El de otro comandante solo si no hay ninguna IP conocida y en 12 s no aparece el tuyo."""
    vivos = {ip: p for ip, p in list(PANELES.items()) if now - p[0] < 60}
    mio = (ranks.get("cmdr") or "").strip().lower()
    mios = [ip for ip, p in vivos.items() if mio and p[2].strip().lower() == mio]
    if PI_IP in vivos and (not PI_AUTO or PI_IP in mios or not mios):
        return PI_IP
    if PI_IP and PI_IP not in PANELES and (not PI_AUTO or now - HOLA_T0 < 8):
        return PI_IP                                         # IP fija, o la conocida que aún no ha tenido tiempo de anunciarse
    otros = mios or (list(vivos) if not PI_AUTO or (not PI_IP and now - HOLA_T0 > 12) else [])
    return max(otros, key=lambda ip: vivos[ip][0]) if otros else PI_IP

def panel_contesta(now):
    p = PANELES.get(PI_IP)
    return bool(p and now - p[0] < 20)

def hola_loop():
    global PI_IP
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        so.bind(("0.0.0.0", HOLA_PORT))
    except OSError as e:
        print("Autodescubrimiento no disponible:", e, flush=True)
        return
    while True:
        try:
            data, addr = so.recvfrom(256)
        except OSError:
            time.sleep(0.5)
            continue
        if not data.startswith(b"ELITEPANEL-HOLA|"):
            continue
        ver, cmdr = (data[16:].decode("utf-8", "ignore").split("|") + ["", ""])[:2]
        if addr[0] not in PANELES:
            print(time.strftime("%H:%M:%S"), "PANEL EN LA RED:", addr[0], ver, cmdr, flush=True)
        PANELES[addr[0]] = (time.time(), ver, cmdr)
        ip, antes = panel_elige(time.time()), PI_IP
        if ip != antes:
            PI_IP = ip
            print(time.strftime("%H:%M:%S"), "PANEL ENCONTRADO en", ip, *PANELES[ip][1:],
                  f"(antes {antes})" if antes else "", flush=True)

pi_conocida(time.time())
''' + fin + s[b:]

    # ---- decir si se envía y, si no, por qué ----
    rep('''print("Sender", SENDER_VER)
''', '''# ---- v1.0b27: decir si se está enviando y, si no, por qué (en la ventana y en sender_estado.json para control_sender) ----
ESTADO_F = os.path.join(HERE, "sender_estado.json")
VIGILA = {"t0": 0.0, "dicho": None, "tdicho": 0.0, "tf": 0.0, "firma": None, "vistos": {}}

def porque_no(ex):
    """En palabras, por qué no sale nada hacia el panel (None = todo bien)."""
    if ex is not None:
        f = os.path.join(DIR, "Status.json")
        if not os.path.isdir(DIR):
            return f"NO ENCUENTRO LA CARPETA DEL JUEGO: {DIR} (revisa DIR, arriba en elite_sender.py)"
        if not os.path.exists(f):
            return f"NO ENCUENTRO EL JUEGO EN: {DIR} (abre Elite y entra en la partida)"
        if isinstance(ex, ValueError):
            try:
                if not os.path.getsize(f):
                    return "EL JUEGO AÚN NO HA ESCRITO DATOS: entra en la partida"
            except OSError:
                pass
        return f"ERROR {type(ex).__name__}: {ex}"
    if not PI_IP:
        return "BUSCANDO EL PANEL EN LA RED: comprueba que la Pi está encendida y en la misma red que este PC"
    if ENVIO["red"] is not None:
        return f"SIN RED hacia {PI_IP}: {ENVIO['red']}"
    return None

def envio_estado(ex=None):
    """Una vez por vuelta. Avisa si el fallo dura 3 s (un fichero a medio escribir no cuenta) y cuando se arregla."""
    now, hora, V = time.time(), time.strftime("%H:%M:%S"), VIGILA
    pi_conocida(now)
    m = porque_no(ex)
    traza = lambda: "".join(traceback.format_exception(type(ex), ex, ex.__traceback__))
    if ex is not None and not isinstance(ex, (OSError, ValueError)):       # fallo del programa: siempre, 1 vez por minuto
        k = f"{type(ex).__name__}: {ex}"[:120]
        if now - V["vistos"].get(k, 0) > 60:
            V["vistos"][k] = now
            print(hora, traza(), flush=True)
    if m is None:
        if V["dicho"]:
            print(hora, "ENVIANDO OTRA VEZ a", PI_IP, flush=True)
        V["t0"], V["dicho"] = 0.0, None
    else:
        V["t0"] = V["t0"] or now
        if now - V["t0"] >= 3 and m != V["dicho"] and (V["dicho"] is None or now - V["tdicho"] > 30):
            V["dicho"], V["tdicho"] = m, now
            print(hora, "NO ENVÍO ·", m, flush=True)
            if isinstance(ex, (OSError, ValueError)) and m.startswith("ERROR"):
                print(traza(), flush=True)
    ok = V["dicho"] is None and now - ENVIO["ok"] < 5
    firma = (ok, V["dicho"], PI_IP, panel_contesta(now))
    if firma != V["firma"] or now - V["tf"] > 5:
        V["firma"], V["tf"] = firma, now
        try:
            with open(ESTADO_F + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"t": now, "ok": ok, "txt": V["dicho"] or "", "ip": PI_IP, "panel": firma[3], "ver": SENDER_VER},
                          fh, ensure_ascii=False)
            os.replace(ESTADO_F + ".tmp", ESTADO_F)
        except OSError:
            pass                                             # lo está leyendo la ventana: a la próxima

print("Sender", SENDER_VER)
''')
    rep('''print("Enviando a", PI_IP or "(buscando el panel en la red...)", PORT)
''', '''print("Enviando a", PI_IP or "(buscando el panel en la red...)", PORT, "(AUTO)" if PI_AUTO else "", flush=True)
if not PI_AUTO and PI_IP.startswith("192.168.") and mi_ip_hacia(PI_IP) and not misma_red(PI_IP):
    print(f'OJO: {PI_IP} no es de la red de este PC ({mi_ip_hacia(PI_IP)}). Pon PI_IP = "AUTO" y buscará la Pi solo.', flush=True)
''')
    rep('''        send(pkt)
        summary = (''', '''        send(pkt)
        envio_estado()
        summary = (''')
    rep('''    except (OSError, ValueError):
        pass
    except Exception:
        traceback.print_exc()
    time.sleep(0.25)
''', '''    except Exception as ex:
        envio_estado(ex)
    time.sleep(0.25)
''')
    compile(s, P, "exec")
    shutil.copy(P, P + ".bak100b26")
    open(P, "w", encoding="utf-8").write(s)
    print("Sender actualizado a v1.0b27 (copia en", P + ".bak100b26)")
    print("  PI_IP:", re.search(r'^PI_IP = "([^"\n]*)"', s, re.M).group(1), " IPs conocidas:", ", ".join(casas))

def control():
    global s
    C = os.path.join(os.path.dirname(os.path.abspath(P)), "control_sender.pyw")
    if not os.path.isfile(C):
        return
    s = open(C, encoding="utf-8-sig").read()
    if "sender_estado.json" in s:
        print("control_sender.pyw ya estaba actualizado"); return
    cambios = [
        ("import os, sys, subprocess, threading, time, tkinter as tk", "import json, os, sys, subprocess, threading, time, tkinter as tk"),
        ('LOG = os.path.join(DIR, "elite_sender.log")\n', 'LOG = os.path.join(DIR, "elite_sender.log")\nEST = os.path.join(DIR, "sender_estado.json")   # lo escribe el sender (v1.0b27) cada pocos segundos\n'),
        ('estado.pack(pady=(14, 8))\n', 'estado.pack(pady=(14, 0))\ndetalle = tk.Label(root, text="", font=("Segoe UI", 9), bg=NEG, fg=GRI, wraplength=440)\ndetalle.pack(pady=(0, 4))\n'),
        ('root.geometry("460x330")', 'root.geometry("460x370")'),
        ('''def comprobar():
    on = corriendo()
    root.after(0, lambda: estado.config(text="● ENVIANDO" if on else "○ PARADO", fg=VER if on else ROJ))
''', '''def situacion():
    """(texto, color, detalle). ENVIANDO solo si el propio sender dice que los datos están saliendo."""
    if not corriendo():
        return "○ PARADO", ROJ, ""
    try:
        with open(EST, encoding="utf-8") as f:
            j = json.load(f)
        reciente = time.time() - j["t"] < 20
    except (OSError, ValueError, KeyError, TypeError):
        j, reciente = {}, False
    if not reciente:
        return "● ABIERTO", NAR, "sin noticias del sender: está arrancando, o es anterior al v1.0b27"
    if j.get("ok"):
        return "● ENVIANDO", VER, f"a {j.get('ip')} · " + ("el panel contesta" if j.get("panel") else "panel sin confirmar")
    return "● SIN ENVIAR", "#ffd000", j.get("txt") or "arrancando..."

def comprobar():
    t, c, d = situacion()
    root.after(0, lambda: (estado.config(text=t, fg=c), detalle.config(text=d, fg=c if t.endswith("SIN ENVIAR") else GRI)))
'''),
        ('''        with open(LOG, encoding="utf-8", errors="replace") as f:
            txt = "".join(f.readlines()[-8:])
''', '''        with open(LOG, "rb") as f:
            b = f.read()
        try:
            txt = b.decode("utf-8")
        except UnicodeDecodeError:
            txt = b.decode("cp1252", "replace")              # Windows escribe el log con sus acentos
        txt = "".join(txt.replace("\\r", "").splitlines(True)[-8:])
'''),
    ]
    for viejo, nuevo in cambios:
        if s.count(viejo) != 1:
            print("control_sender.pyw no es el que conozco: no lo he tocado. Copia el de la carpeta del zip.")
            return
        s = s.replace(viejo, nuevo)
    compile(s, C, "exec")
    shutil.copy(C, C + ".bak100b26")
    open(C, "w", encoding="utf-8").write(s)
    print("control_sender.pyw actualizado: ENVIANDO solo si envía de verdad")

sender()
control()
