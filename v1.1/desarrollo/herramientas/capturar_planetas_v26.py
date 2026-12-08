#!/usr/bin/env python3
"""Capturas de la v2.6 (PLANETAS): listas, ficha, auto, SISTEMA y toques. Uso: python3 capturar_planetas_v26.py PANEL.py SALIDA SYSBIO.json"""
import os, sys, copy, json
sys.path.insert(0, "/home/claude/panel-elite/v1.1/desarrollo/herramientas")
import cargar, capturar_exobio_v22 as EX
ARGV = list(sys.argv)
C = cargar.C; T0 = C.T0
P = cargar.cargar(os.path.abspath(ARGV[1])); pg = P.pygame
out = os.path.abspath(ARGV[2]); os.makedirs(out, exist_ok=True)
P.save_cfg = lambda *a, **k: None
sb = json.load(open(ARGV[3]))
d0 = C.datos(P)
sysn = "Meshcore Caspian"
# más planetas de prueba
extra = []
for i, (nm, bio, mn, geo, dist, g, x5) in enumerate([("A 1", 2, 0, 0, 420, 0.31, False), ("A 5 a", 3, 12, 1, 1290, 2.9, True),
                                                    ("B 2", 0, 8, 4, 3100, 0.12, False), ("C 1 b", 6, 0, 0, 5200, 1.7, False),
                                                    ("C 3", 1, 0, 0, 6100, 0.05, True), ("C 4", 5, 40, 2, 7400, 0.6, False),
                                                    ("D 1", 0, 3, 0, 9900, 0.08, False), ("D 2", 2, 0, 0, 10500, 0.2, False)]):
    p = copy.deepcopy(sb["list"][0]); p.update(n=f"{sysn} {nm}", d=dist, g=g, x5=x5, s={k: v for k, v in (("bio", bio), ("min", mn), ("geo", geo)) if v})
    if not bio: p.update(gen=[], v=0)
    if i == 3: p.update(gen=[], v=0)
    if i == 5: p["done"] = [x[0] for x in p["gen"]]
    extra.append(p)
sb["list"] += extra
d0.update(system=sysn, sysbio=sb, explo={"system": sysn, "total": 49, "scanned": 49})
d0["bio"] = {"lat": 10.0, "lon": 20.0, "R": 3000000, "hdg": 35, "unsold": 3, "unsold_cr": 12000000}
d0["station"] = {}
orb = [{"id": 0, "name": sysn + " A", "cls": "ESTRELLA K", "dist": 0, "star": "K", "r": 500000, "value": 1200, "t": T0, "par": []}]
for k, p in enumerate(sb["list"]):
    orb.append({"id": k + 1, "name": p["n"], "cls": p.get("cls") or "ROCOSO", "dist": p["d"], "a": (k + 1) * 9e10, "e": 0.01, "i": 0, "w": 0, "W": 0,
                "P": (k + 1) * 8e5, "M": k * 40, "t": T0, "r": 3000, "value": 50000, "pc": "Rocky body", "par": [["Star", 0]]})
d0["orbits"] = orb
for k in range(6):
    q = copy.deepcopy(extra[0]); q.update(n=f"{sysn} E {k}", d=20000 + k * 100); sb["list"].append(q)
def panel(d, v, nom, tam=(1280, 800), now=T0):
    P.BIG["w"], P.BIG["h"] = tam
    S = pg.Surface(tam); P.state["data"] = d; P.state["rx"] = T0
    P.ui.update(view=v, alert=None, idle_on=False); P.xa["a"] = None
    ok = P.lienzo_dibuja(S, P.lz_panel_dibuja, v, d, d.get("Flags", 0), now, True)
    pg.image.save(S, os.path.join(out, nom + ".png")); return ok, S
def toca_hit(v, d, pred, tam=(1280, 800)):
    panel(d, v, "_t", tam)
    hit = next(((r, a) for r, a in reversed(P.LZ["phits"]) if pred(a)), None)
    if not hit: print("NO HIT", v); return False
    P.ui["view"] = v
    return P.lz_panel_toque(hit[0].centerx, hit[0].centery)
fuera = copy.deepcopy(d0); fuera["Flags"] = 1 << 4; fuera["body"] = None
print(panel(fuera, 73, "73_lista")[0], panel(fuera, 74, "74_lista")[0])
P.cfg["plorden"] = "v"; panel(fuera, 73, "73_lista_valor"); panel(fuera, 74, "74_lista_cantidad"); P.cfg["plorden"] = "d"
cerca = copy.deepcopy(d0); cerca["Flags"] = 1 << 21; cerca["body"] = f"{sysn} A 3"
panel(cerca, 73, "73_cerca_ficha"); panel(cerca, 74, "74_cerca_ficha")
sup = copy.deepcopy(cerca); sup["Flags"] = (1 << 21) | 2
sup["bio"].update(body=f"{sysn} A 3", signals=4, genuses=["Bacterium", "Stratum", "Osseus", "Tubérculos sinuosos"], done=["Bacterium"],
                  species="Osseus Discus", genus="Osseus", variant="Esmeralda", step=1, range=800, pts=[[10.001, 20.001]], value=12934600, exact=False, bonus=True)
panel(sup, 73, "73_superficie"); panel(sup, 74, "74_superficie")
panel(fuera, 72, "_x"); P.orr["sel"] = 2
print("72:", panel(fuera, 72, "72_sistema")[0])
print("sis->ficha", toca_hit(72, fuera, lambda a: a[0] == "plsis"), P.ui["view"], P.PL["man"].get(73)); P.PL["man"] = {}
# toques
print("fila ->", toca_hit(73, fuera, lambda a: a[0] == "plfila" and a[2].endswith("C 4")), P.PL["man"].get(73))
panel(fuera, 73, "73_ficha_tocada")
print("LISTA ->", toca_hit(73, fuera, lambda a: a[:3] == ("plmodo", 73, "lista")), P.PL["man"].get(73))
print("orden ->", toca_hit(73, fuera, lambda a: a[0] == "plorden"), P.cfg.get("plorden")); P.cfg["plorden"] = "d"
print("pag ->", toca_hit(73, fuera, lambda a: a[0] == "plpag"), P.PL["pg"])
P.PL["man"] = {}; P.PL["pg"] = {}
print("cerca LISTA ->", toca_hit(73, cerca, lambda a: a[:3] == ("plmodo", 73, "lista")), P.PL["man"].get(73)); panel(cerca, 73, "73_cerca_lista_manual")
print("AUTO ->", toca_hit(73, cerca, lambda a: a[:3] == ("plmodo", 73, "auto")), P.PL["man"].get(73))
P.PL["man"] = {}
# tras 60 s vuelve solo
P.PL["man"][73] = ("lista",); P.PL["mt"][73] = T0 - 61; print("caduca:", P.pl_modo(73, cerca, T0))
# auto apagado
P.cfg.setdefault("autoev", {})["plaauto"] = False; print("auto off cerca:", P.pl_modo(73, cerca, T0), P.pl_modo(74, cerca, T0)); P.cfg["autoev"]["plaauto"] = True
# sin sysbio (sender viejo): como antes
viejo = copy.deepcopy(fuera); viejo.pop("sysbio"); panel(viejo, 73, "73_sender_viejo")
# 1024x600
panel(fuera, 73, "73_lista_1024", (1024, 600)); panel(cerca, 73, "73_ficha_1024", (1024, 600))
# tablero 4 cuadros
for nom, d in (("tab_fuera", fuera), ("tab_cerca", cerca)):
    S = pg.Surface((1280, 800)); P.BIG["w"], P.BIG["h"] = 1280, 800; P.BIG["surf"] = S
    P.state["data"] = d; P.ui.update(view=0, alert=None, idle_on=False); P.xa["a"] = None; P.cfg["bigmode"] = "4"
    P.LZ["cel"] = {}; P.BIG["rects"] = []; P.LZ["lleno"] = "tablero"; P.cfg["hdmi"] = "tablero"
    P.BIG_SEL = getattr(P, "BIG_SEL", None)
    r = P.lz_tablero(S, d, d["Flags"], T0); pg.image.save(S, os.path.join(out, nom + ".png")); print(nom, r, P.big_mode(d, d["Flags"]))
# celdas sueltas
for v in (73, 74):
    for nom, d in (("fuera", fuera), ("cerca", cerca)):
        Ls = pg.Surface((P.CW0, P.CH0)); Lz = P.LienzoSurf(Ls, 1.0, 1.0) if False else None
