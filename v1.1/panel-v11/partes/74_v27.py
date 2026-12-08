# Panel v2.7 «Optimización» (parte 74) · el sender no cambia (sigue el v1.0b25)
# Dos interruptores en AJUSTES > OPCIONES > ALERTAS (encendidos de fábrica):
#   «AHORRO CPU: DIBUJAR SOLO SI CAMBIA»
#     - HDMI en FPS AUTO y pantalla quieta (las que se mueven ya van a 10/s y no se tocan): solo se dibuja si llega
#       un dato distinto, tocas algo, cambia la pantalla o hay un aviso; si no, una vez por segundo (el reloj).
#     - Paquetes del sender idénticos al anterior (sin contar la hora del PC): no se vuelven a descomprimir y leer.
#     - Panel pequeño de 480x320 cuando no se ve (Pi sin pantalla pequeña, HDMI en 4 CUADROS y sin EMITIR):
#       ~3 veces por segundo en vez de 10 (sigue vigilando avisos, núcleo, escudos…); al tocar, 10 al momento.
#   «AHORRO CPU: REPOSO SIN JUEGO (5 MIN)»
#     - 5 min sin paquetes del sender o con los datos sin cambiar (juego cerrado): 1 imagen por segundo en todo.
#       Sale al momento al tocar o al llegar un dato distinto. Entradas y salidas en AJUSTES > LOG.
# main() y udp_loop() redefinidas aquí (copias de las partes 08 y 01 con lo de arriba).
import re as _re27

EV_LIST.append(("cpuahorro", "AHORRO CPU: DIBUJAR SOLO SI CAMBIA"))
EV_LIST.append(("cpureposo", "AHORRO CPU: REPOSO SIN JUEGO (5 MIN)"))

OPT = {"dsig": 0, "recent": [], "last": None, "sigt": time.time(), "tap": 0.0, "bigt": 0.0, "bsig": None,
       "rep": False, "boot": time.time(), "n": 0, "iguales": 0, "cambios": 0, "big": 0, "saltos": 0, "peq": 0, "t0": time.time()}
OPT_REPOSO_S = 300           # sin datos nuevos ni toques durante 5 min: reposo
OPT_DESPIERTO_S = 60         # tras tocar, un minuto sin reposo
OPT_PEQ_CADA = 3             # panel pequeño que no se ve: 1 de cada 3 vueltas (~3/s)
_PCNOW27 = _re27.compile(rb'"pcnow": *[-0-9.eE+]+')

def opt_on(k):
    return (cfg.get("ev") or {}).get(k, True)     # no depende del interruptor general de ALERTAS

def opt_toque():
    OPT["tap"] = time.time()
    if OPT["rep"]:
        TAP_EV.set()

_on_tap_v27 = on_tap

def on_tap(x, y):
    opt_toque()
    return _on_tap_v27(x, y)

_big_tap_v27 = big_tap

def big_tap(xn, yn):
    opt_toque()
    return _big_tap_v27(xn, yn)

# ---------- UDP: copia de la parte 01 + paquetes repetidos ----------
def udp_loop():
    import zlib
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("0.0.0.0", UDP_PORT))
    while True:
        pkt, addr_ = s.recvfrom(65535)
        state["pc"] = addr_[0]
        try:
            if pkt[:1] == b"Z":
                pkt = zlib.decompress(pkt[1:])
        except Exception:
            continue
        ahorro = opt_on("cpuahorro") or opt_on("cpureposo")
        if ahorro and not pkt.startswith(b'{"log"'):
            m = _PCNOW27.search(pkt)
            crc = zlib.crc32(_PCNOW27.sub(b"", pkt, count=1))
            OPT["n"] += 1
            if crc not in OPT["recent"]:                  # contenido nuevo (no visto en los 3 últimos)
                OPT["dsig"] += 1; OPT["sigt"] = time.time(); OPT["cambios"] += 1
                if OPT["rep"]:
                    TAP_EV.set()
            OPT["recent"] = (OPT["recent"] + [crc])[-3:] if crc not in OPT["recent"] else OPT["recent"]
            if crc == OPT["last"] and opt_on("cpuahorro"):
                OPT["iguales"] += 1                       # idéntico al anterior: solo la hora del PC
                with lock:
                    if state["data"] is not None:
                        if m:
                            try:
                                state["data"]["pcnow"] = float(m.group().split(b":")[1])
                            except ValueError:
                                pass
                        state["rx"] = time.time()
                        continue
            OPT["last"] = crc
        try:
            d = json.loads(pkt)
        except Exception:
            continue
        with lock:
            if "log" in d:
                if not ui["pause"]:
                    state["log"].append(d["log"])
            else:
                old = state["data"] or {}
                for k, v in old.items():          # lo que no ha cambiado no viene: se conserva
                    if k not in d:
                        d[k] = v
                try:
                    d = mkt_recuenta(d)            # v1.1.10d: el mercado con la carga de AHORA (parte 24)
                except NameError:
                    pass
                state["data"] = d
                state["rx"] = time.time()

# ---------- reposo ----------
def opt_reposo(now):
    rep = (opt_on("cpureposo") and now - OPT["tap"] > OPT_DESPIERTO_S and
           (now - max(state.get("rx", 0), OPT["boot"]) > OPT_REPOSO_S or now - OPT["sigt"] > OPT_REPOSO_S))
    if rep != OPT["rep"]:
        OPT["rep"] = rep
        plog("AHORRO CPU: " + ("REPOSO (1 imagen por segundo)" if rep else "fuera del reposo"))
    return rep

def _opt_escalares(dic):
    return tuple((k, v) for k, v in list(dic.items()) if v is None or isinstance(v, (int, float, str, bool)))

def opt_firma(now):
    return (OPT["dsig"], _opt_escalares(ui), _opt_escalares(LZ), cfg.get("hdmi"), cfg.get("bigmode"))

def opt_aviso(now):
    a = ui.get("alert")
    if isinstance(a, dict) and (a.get("until") or 0) > now:
        return True
    if xa.get("a") is not None:
        return True
    return any((t or 0) > now for t in list(flash.values()) if isinstance(t, (int, float)))

# ---------- HDMI ----------
_big_go_v27 = big_go

def big_go(surf):
    r = _big_go_v27(surf)                              # siempre: vigilante, consumo y modo PANEL
    try:
        now = time.time()
        if OPT["rep"]:
            r = now - OPT["bigt"] >= 1.0
        elif (r and opt_on("cpuahorro") and cfg.get("bigfps", "AUTO") == "AUTO" and not BIG.get("fast")
              and not hdmi_panel() and not opt_aviso(now) and now - OPT["tap"] > 2):
            f_ = opt_firma(now)
            if f_ == OPT["bsig"] and now - OPT["bigt"] < 1.0:
                OPT["saltos"] += 1
                r = False
            else:
                OPT["bsig"] = f_
        if r:
            OPT["bigt"] = now; OPT["big"] += 1
    except Exception as e:
        log_exc("ahorro cpu hdmi", e)
    return r

def opt_resumen(now):
    if now - OPT["t0"] < 600:
        return
    dt = now - OPT["t0"]
    n = OPT["n"] or 1
    plog(f"AHORRO CPU (10 min): paquetes iguales {OPT['iguales'] * 100 // n} %, datos nuevos {OPT['cambios']}, "
         f"HDMI {OPT['big'] / dt:.1f}/s (saltadas {OPT['saltos']}), panel pequeño {OPT['peq'] / dt:.1f}/s"
         + (", en REPOSO" if OPT["rep"] else ""))
    OPT.update(t0=now, n=0, iguales=0, cambios=0, big=0, saltos=0, peq=0)

def opt_peq_hace_falta(now):
    """El panel pequeño se ve o alguien lo usa: pantalla de verdad, HDMI en PANEL, EMITIR con alguien mirando, toques."""
    return (not SMALL.get("null") or hdmi_panel() or (cfg.get("stream") and stream.get("clients", 0) > 0)
            or now - OPT["tap"] < 3 or not opt_on("cpuahorro"))

# ---------- bucle principal: copia de la parte 08 con el ahorro ----------
def main():
    T0 = time.time()
    load_cfg()
    ev_migrate()
    make_sounds()
    play_inicio()
    load_fonts()
    surf = pygame.Surface((W, H))
    dev, bpp, stride = find_fb()
    SMALL["null"] = dev == "/dev/null"
    print("Framebuffer", dev, bpp, "bpp")
    print(f"Panel {PANEL_VER.split(' · ')[0]} listo en {time.time() - T0:.1f} s")
    if cfg.get("stream"):
        stream_start()
    threading.Thread(target=udp_loop, daemon=True).start()
    threading.Thread(target=touch_loop, daemon=True).start()
    threading.Thread(target=touch_loop2, daemon=True).start()
    threading.Thread(target=mouse_loop, daemon=True).start()
    threading.Thread(target=obs_loop, daemon=True).start()
    last = None
    vuelta = 0
    with open(dev, 'r+b', buffering=0) as fb:
        while True:
            now = time.time()
            try:
                rep = opt_reposo(now)
                opt_resumen(now)
                pinta = rep or opt_peq_hace_falta(now) or vuelta % OPT_PEQ_CADA == 0
            except Exception as e:
                log_exc("ahorro cpu", e)
                rep, pinta = False, True
            vuelta += 1
            if pinta:
                OPT["peq"] += 1
                if ui.get("bye"):
                    draw_bye(surf)
                else:
                    render(surf)
                    decorate(surf)
                    if not SMALL.get("null"):
                        draw_borders(surf)
                    rhino_banner(surf)
                draw_pointer(surf)
                PANEL_SURF[0] = surf
            BIG["n"] += 1
            if big_go(surf):
                big_frame()
                stream_snap(surf)
            if pinta:
                data = to_fb_bytes(surf, bpp, stride)
                if data != last:
                    fb.seek(0); fb.write(data); last = data
            TAP_EV.wait(1.0 if rep else 0.1); TAP_EV.clear()

CHANGES.append(("2.7", "AHORRO CPU (AJUSTES > OPCIONES > ALERTAS): DIBUJAR SOLO SI CAMBIA (HDMI quieta solo con cambios o 1/s, paquetes repetidos sin leer, panel pequeño que no se ve a ~3/s) y REPOSO SIN JUEGO (5 min sin datos nuevos: 1 imagen por segundo)"))
PANEL_VER = "v2.7 · 08/12/2026 11:00"
