# Panel v2.9 «AUTOSALTO: VISION IA» (parte 76) · el sender no cambia (v1.0b25); necesita el autosalto v0.87
# En 3 NAVEGACIÓN > AUTOSALTO, a la derecha de FASE, un cuadro pequeño «VISION IA» con el número de veces que el
# autosalto ha leído la brújula con el modelo YOLO en la gráfica (campo «vision» del AS2, = VIS["usos"]).
#   - «—» si el autosalto no lo manda (versión anterior a la v0.87 o VISION apagado en el autosalto).
#   - El texto de FASE se acorta para dejarle sitio.
# Se apaga en ALERTAS > AUTOSALTO: VISION IA. Sin CPU extra: se dibuja con los paquetes del autosalto (1/s).

EV_LIST.append(("asvision", "AUTOSALTO: VISION IA"))

def as29_on():
    return (cfg.get("ev") or {}).get("asvision", True)

def as29_caja(surf, st):
    """Cuadro pequeño (2 cifras) pegado a la derecha de la columna izquierda."""
    y0 = TOP + 20
    lw = tw_(F["tiny"], "VISION IA")
    r = pygame.Rect(236 - lw - 14, y0 + 84, lw + 14, 30)
    pygame.draw.rect(surf, BLACK, (8, y0 + 95, 230, 19))           # FASE hasta el cuadro
    put(surf, F["btn"], st.get("fase") or "—", (8, y0 + 96), ORANGE, r.x - 14)
    pygame.draw.rect(surf, BLACK, r)
    pygame.draw.rect(surf, BLUE, r, 1, border_radius=3)
    put(surf, F["tiny"], "VISION IA", (r.centerx, r.y + 2), ORANGE, anchor="midtop")
    v = st.get("vision")
    put(surf, F["small"], str(v) if isinstance(v, int) else "—", (r.centerx, r.y + 13),
        WHITE if isinstance(v, int) else DIM, r.w - 6, "midtop")

_view_autosalto_v29 = view_autosalto

def view_autosalto(surf, d, flags, now):
    _view_autosalto_v29(surf, d, flags, now)
    if as29_on():
        as29_caja(surf, AS["st"] or {})

VIEWS[230] = view_autosalto
LZ_PANEL[230] = lz_adaptada(230)

CHANGES.append(("2.9", "AUTOSALTO: cuadro VISION IA junto a FASE con las veces que el autosalto ha usado el modelo de visión en la gráfica (autosalto v0.87); ALERTAS > AUTOSALTO: VISION IA"))
PANEL_VER = "v2.9 · 08/12/2026 21:45"
