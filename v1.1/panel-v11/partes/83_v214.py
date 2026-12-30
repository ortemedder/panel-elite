# Panel v2.14 «AUTOSALTO: 9 procesos y más rápido» (parte 83, y las líneas de PROCESO de las partes 75 y 77)
# El sender no cambia (sigue el v1.0b28). Va con el autosalto v2.0 beta 170; con la 169 falta el 6, el portanaves del
# final y que INICIAR use las casillas del lanzador.
#   1) PROCESO con los 9: 6 PERDIDO EN LA N, 7 PORTANAVES, 8 ATERRIZAR y 9 RODEAR PLANETA. Los apagados salen solo con su
#      número y el que está en marcha con su nombre y su color. El 6 al 9 se saben por la FASE. En pausa se queda el último.
#   2) TIEMPO POR FASE (VIAJE): el 6 cuenta en «En la N»; el 7, 8 y 9, en «Portanaves».
#   3) DESTINO ALCANZADO dice si ha aterrizado en el portanaves o se ha quedado al lado.
#   4) MÁS RÁPIDO: la pantalla AUTOSALTO se dibuja al llegar algo del autosalto y, si no, 2 veces por segundo (antes, con cada
#      dato del juego); el panel pequeño que no se ve va a ~3/s, como en el tablero; en el tablero, un cambio de fase o de salto
#      se dibuja al momento; y los textos ya dibujados se guardan (como mucho, 8 MB).
# ALERTAS: AUTOSALTO: LOS 9 PROCESOS · AHORRO CPU: PANTALLA AUTOSALTO · AHORRO CPU: GUARDAR TEXTOS

EV_LIST.append(("asnueve", "AUTOSALTO: LOS 9 PROCESOS"))
EV_LIST.append(("asrapido", "AHORRO CPU: PANTALLA AUTOSALTO"))
EV_LIST.append(("cputextos", "AHORRO CPU: GUARDAR TEXTOS"))

# ---------------------------------------------------------------------------------------------------------------
# 1) Los 9 procesos
# ---------------------------------------------------------------------------------------------------------------
A14_PROCS = AS28_PROCS + (("6", "PERDIDO EN LA N"), ("7", "PORTANAVES"), ("8", "ATERRIZAR"), ("9", "RODEAR PLANETA"))
A14_FASE = (("proceso 6", "6"), ("proceso 9", "9"), ("yendo al fleet carrier", "7"), ("aterrizando", "8"),
            ("destino alcanzado", ""))
A14 = {"pr": "", "sig": None, "t": 0.0}
A10_PCOL.update({"6": (0, 190, 200), "7": ORANGE, "8": GREEN, "9": YELLOW})

def a14_num(st):
    """Número del proceso en marcha, en texto («» si ninguno)."""
    f = (st.get("fase") or "").lower()
    if f == "en pausa" and A14["pr"]:
        return A14["pr"]
    pr = next((n for k, n in A14_FASE if f.startswith(k)), None)
    A14["pr"] = str(st.get("proc") or "") if pr is None else pr
    return A14["pr"]

_as28_fichas_v213b = as28_fichas

def as28_fichas(st):
    if not opt_on("asnueve"):
        return _as28_fichas_v213b(st)
    pr = "" if st.get("fin") else a14_num(st)
    return [(n, f"{n} {t}" if n == pr else n, n == pr) for n, t in A14_PROCS]

# ---------------------------------------------------------------------------------------------------------------
# 2) Tiempo por fase
# ---------------------------------------------------------------------------------------------------------------
A12_GR = A12_GR + (("proceso 6", "En la N"), ("yendo al fleet carrier", "Portanaves"), ("aterrizando", "Portanaves"),
                   ("proceso 9", "Portanaves"))

# ---------------------------------------------------------------------------------------------------------------
# 3) Cómo ha quedado la nave en el destino (campo «fc» del autosalto beta 170: [indicativo, aterrizada])
# ---------------------------------------------------------------------------------------------------------------
def a14_fc():
    st = AS["st"] or {}
    fc = st.get("fc")
    if not st.get("fin") or not isinstance(fc, (list, tuple)) or len(fc) != 2:
        return ""
    return (("aterrizado en " if fc[1] else "junto a ") + (str(fc[0] or "") or "un portanaves"))

_a12_txt_v213b = a12_txt

def a12_txt(f):
    t = _a12_txt_v213b(f)
    fc = a14_fc() if f.get("tipo") == "destino" else ""
    return f"{t} · {fc}" if fc else t

_a11_cartel_v213b = a11_cartel

def a11_cartel(L, r, av, modo):
    fin, fc = (av or {}).get("fin"), a14_fc()
    if fin and fc and modo != "toda":
        av = dict(av, fin=dict(fin, dest=f"{fin.get('dest') or '?'} · {fc}"))
    return _a11_cartel_v213b(L, r, av, modo)

# ---------------------------------------------------------------------------------------------------------------
# 4) Más rápido
# ---------------------------------------------------------------------------------------------------------------
def a14_solo(now):
    """La HDMI enseña AUTOSALTO en el MENÚ y nadie la está tocando ni hay avisos."""
    return (ui.get("view") == 230 and LZ.get("pv") == 230 and hdmi_panel() and lienzo_on() and opt_on("asrapido")
            and cfg.get("bigfps", "AUTO") == "AUTO" and not opt_aviso(now) and now - OPT["tap"] > 2
            and now - mouse.get("t", 0) > 2)

def a14_firma():
    d = state["data"] or {}
    log = AS["log"]
    return (AS["t"], len(log), log[-1] if log else "", _opt_escalares(ui), cfg.get("as_tab"), cfg.get("as_modo"),
            d.get("system"), len(d.get("route") or ()), (d.get("asviaje") or {}).get("t"), OPT["rep"], MFIX["on"])

_big_go_v213b = big_go

def big_go(surf):
    r = _big_go_v213b(surf)
    try:
        now = time.time()
        if a14_solo(now):
            f = a14_firma()
            nuevo_ = f != A14["sig"]
            if (r or nuevo_) and not OPT["rep"]:
                toca = nuevo_ or now - A14["t"] >= 0.5
                if r and not toca:
                    OPT["big"] -= 1; OPT["saltos"] += 1
                elif toca and not r:
                    OPT["big"] += 1
                r = toca
            if r:
                A14.update(sig=f, t=now)
        else:
            A14["sig"] = None
    except Exception as e:
        log_exc("ahorro cpu autosalto", e)
    return r

_opt_peq_v213b = opt_peq_hace_falta

def opt_peq_hace_falta(now):
    if (SMALL.get("null") and not (cfg.get("stream") and stream.get("clients", 0) > 0) and opt_on("cpuahorro")
            and a14_solo(now)):
        return False                                     # nadie ve el panel pequeño: ~3/s (sigue vigilando los avisos)
    return _opt_peq_v213b(now)

_opt_firma_v213b = opt_firma

def opt_firma(now):
    st = (AS["st"] or {}) if opt_on("asrapido") else {}
    return _opt_firma_v213b(now) + (st.get("fase"), st.get("salto"), st.get("fin"), st.get("pausa"))

# --- textos guardados: la misma letra, texto y color no se vuelven a dibujar ---
TXC = {"img": {}, "tam": {}, "b": 0}
TXC_MAX = 8_000_000

_fp_render_v213b, _fp_size_v213b = FontProxy.render, FontProxy.size

def _fp_render(self, *a, **k):
    if k or len(a) != 3 or not opt_on("cputextos"):
        return _fp_render_v213b(self, *a, **k)
    key = (self.real, a[0], a[1], tuple(a[2]) if isinstance(a[2], (list, tuple, pygame.Color)) else a[2])
    t = TXC["img"].get(key)
    if t is None:
        t = self.real.render(*a)
        n = t.get_pitch() * t.get_height()
        if TXC["b"] + n > TXC_MAX:                       # lleno: se vacía entero (los segundos y los números van cambiando)
            TXC["img"].clear(); TXC["b"] = 0
        TXC["img"][key] = t
        TXC["b"] += n
    HI_IDS.add(id(t)); HI_KEEP.append(t)
    return t

def _fp_size(self, text):
    if not opt_on("cputextos"):
        return _fp_size_v213b(self, text)
    key = (self.real, self.f, text)
    r = TXC["tam"].get(key)
    if r is None:
        if len(TXC["tam"]) > 6000:
            TXC["tam"].clear()
        r = TXC["tam"][key] = _fp_size_v213b(self, text)
    return r

FontProxy.render, FontProxy.size = _fp_render, _fp_size

CHANGES.append(("2.14", "AUTOSALTO: PROCESO con los 9 (6 PERDIDO EN LA N, 7 PORTANAVES, 8 ATERRIZAR, 9 RODEAR PLANETA; el que está en marcha, con su nombre), Portanaves en TIEMPO POR FASE y DESTINO ALCANZADO dice si ha aterrizado; más rápido: la pantalla AUTOSALTO solo se dibuja cuando hace falta y los textos ya dibujados se guardan; ALERTAS: LOS 9 PROCESOS, PANTALLA AUTOSALTO y GUARDAR TEXTOS; con el autosalto beta 170, INICIAR usa las casillas del lanzador"))
PANEL_VER = "v2.14 · 30/12/2026 08:50"
