# Panel Elite v2.4 · parte 66: v2.4b2 — aviso CAZA DESTRUIDO (copiloto) y CAZA LISTO
#   - Cuando el caza que pilota tu copiloto pasa de LANZADO a DESTRUIDO (FighterDestroyed): aviso rojo a pantalla
#     entera «CAZA DESTRUIDO» con el nombre del copiloto y alarma. Si lo pilotabas tú, no sale (ya lo ves).
#   - Cuando termina de reconstruirse (FighterRebuilt): aviso verde corto «CAZA LISTO».
#   - Se encienden / apagan en AJUSTES > ALERTAS («CAZA DESTRUIDO», «CAZA LISTO»); el sonido en SONIDO.
#   - Solo cambia el panel: usa el estado del caza que ya manda el sender (b21). No gasta CPU (una comparación
#     por paquete).

EV_LIST.append(("fdead", "CAZA DESTRUIDO (COPILOTO)"))
EV_LIST.append(("fready", "CAZA LISTO"))

FCZ = {"prev": None}

def caza_aviso(d):
    f = (d or {}).get("fighter") or {}
    st, prev = f.get("state"), FCZ["prev"]
    FCZ["prev"] = st
    if st == prev or prev is None:
        return                                           # sin cambio, o el primer paquete tras arrancar
    pil = f.get("pilot") or ""
    if st == "dead" and prev == "out" and pil != "Tu":
        plog(f"CAZA DESTRUIDO ({pil or 'copiloto'})")
        if ev_on("fdead"):
            _xa_show("fdead", col=RED, title="CAZA DESTRUIDO", big=(pil or "TU COPILOTO").upper(),
                     lines=["el copiloto está bien", "reconstruyendo en el hangar"], secs=6)
    elif st == "ready" and prev == "dead":
        plog("CAZA LISTO")
        if ev_on("fready"):
            _xa_show("fready", col=GREEN, title="CAZA LISTO", big="RECONSTRUIDO",
                     lines=["ya puedes lanzarlo"], secs=3)

_mkt_recuenta_v24b2 = mkt_recuenta

def mkt_recuenta(d):
    try:
        caza_aviso(d)
    except Exception as ex:
        plog(f"aviso caza: {ex}")
    return _mkt_recuenta_v24b2(d)

CHANGES.append(("2.4b2", "Aviso CAZA DESTRUIDO con el nombre del copiloto (y alarma) y aviso CAZA LISTO al reconstruirse; se apagan en AJUSTES > ALERTAS"))

# v2.4b2b: RESUMEN DEL DÍA daba «'float' object is not callable» tras reiniciar la Pi: al crear /tmp/panel_caja.wav,
# la parte 60 usaba una variable «dur» que tapaba la función dur() (arreglado en la parte 60).
CHANGES.append(("2.4b2b", "Arreglo: RESUMEN DEL DÍA daba «'float' object is not callable» después de reiniciar la Pi"))
PANEL_VER = "v2.4b2b · 01/12/2026 20:40"
