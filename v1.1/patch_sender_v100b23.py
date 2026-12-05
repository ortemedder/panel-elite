#!/usr/bin/env python3
# Sender v1.0 beta 23 (desde la beta 22), para el panel v2.4b5:
# - AUTOSALTO desde el panel (3 NAVEGACIÓN > AUTOSALTO). El autosalto es otro programa (repo autosalto-elite, v0.36):
#     INICIAR: el sender abre «autosalto.py --panel» en una ventana propia (AUTOSALTO_PY, por defecto F:\autosalto).
#              Si ya lo arrancó y sigue abierto, no abre otro (y el autosalto tampoco deja arrancar dos).
#     PARAR:   el sender le pasa PARAR al autosalto (UDP 47806 en el propio PC); para igual que con FIN.
#   Lo que hace el sender sale en el REGISTRO de la pantalla AUTOSALTO del panel (UDP 47805, «AS1 … [PC] …»).
#   El estado (salto, fase, combustible, contador y medias) lo manda el propio autosalto a la Pi.
# Uso:  python patch_sender_v100b23.py elite_sender.py   (deja una copia elite_sender.py.bak100b22)
import shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8").read()
if 'SENDER_VER = "v1.0b23"' in s:
    sys.exit("Ya estaba aplicado")
if 'SENDER_VER = "v1.0b22"' not in s:
    sys.exit("Este parche es para el sender v1.0b22 (aplica antes patch_sender_v100b22.py)")
shutil.copy(P, P + ".bak100b22")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70])
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b22"', 'SENDER_VER = "v1.0b23"')

# 1) la orden del panel
rep('''        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-KEYS|"):''',
    '''        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-AUTOSALTO|"):                     # v1.0b23
            threading.Thread(target=autosalto_orden, args=(data[21:].decode("utf-8", "ignore").strip(),), daemon=True).start()
        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-KEYS|"):''')

# 2) arrancar / parar el autosalto
rep('''threading.Thread(target=kill_loop, daemon=True).start()
''', '''threading.Thread(target=kill_loop, daemon=True).start()


# ---------- v1.0b23: AUTOSALTO desde el panel (el autosalto es otro programa: repo autosalto-elite) ----------
AUTOSALTO_PY = r"F:\\autosalto\\autosalto.py"   # donde esta el autosalto en este PC
AUTOSALTO_PORT, AUTOSALTO_LOG = 47806, 47805     # ordenes al autosalto / registro hacia la Pi
autosalto_proc = [None]

def autosalto_msg(txt):
    """Linea para el REGISTRO de la pantalla AUTOSALTO del panel (mismo formato que el autosalto)."""
    print(time.strftime("%H:%M:%S"), "AUTOSALTO:", txt, flush=True)
    try:
        sock.sendto(("AS1 " + time.strftime("%H:%M:%S") + " [PC] " + txt).encode("utf-8")[:190], (PI_IP, AUTOSALTO_LOG))
    except OSError:
        pass

def autosalto_orden(orden):
    import subprocess
    if orden == "INICIAR":
        p = autosalto_proc[0]
        if p is not None and p.poll() is None:
            autosalto_msg("ya esta en marcha"); return
        if not os.path.isfile(AUTOSALTO_PY):
            autosalto_msg("no encuentro " + AUTOSALTO_PY + " (cambia AUTOSALTO_PY en elite_sender.py)"); return
        try:
            # ventana propia; si el autosalto falla al arrancar se queda abierta para leer el error
            autosalto_proc[0] = subprocess.Popen(["cmd", "/c", sys.executable, AUTOSALTO_PY, "--panel", "||", "pause"],
                                                 cwd=os.path.dirname(AUTOSALTO_PY),
                                                 creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            autosalto_msg("arrancando el autosalto...")
        except Exception as e:
            autosalto_msg("no se pudo arrancar: " + str(e)[:80])
    elif orden == "PARAR":
        try:
            so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            so.sendto(b"PARAR", ("127.0.0.1", AUTOSALTO_PORT)); so.close()
            autosalto_msg("orden PARAR enviada")
        except OSError as e:
            autosalto_msg("no se pudo parar: " + str(e)[:60])
''')
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b23")
