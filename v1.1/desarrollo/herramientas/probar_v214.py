#!/usr/bin/env python3
"""Pruebas y fotos de la v2.14 (los 9 procesos, portanaves en el destino y textos guardados). Uso: python3 probar_v214.py PANEL.py SALIDA"""
import os, sys
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); ARGS = list(sys.argv)
s = open(os.path.join(AQUI, "capturar_autosalto_v212.py"), encoding="utf-8").read()
exec(s[:s.index('P.A12F.update(rid=')])
EXC = []; _lx = P.log_exc
P.log_exc = lambda n, e, *a: EXC.append((n, repr(e)))
mal, n = [], 0
def ok(que, x):
    global n
    n += 1
    if not x: mal.append(que)
P.cfg["ev"].update(asnueve=True)
CASOS = [("1", 1, "Alineando"), ("2", 2, "Repostando"), ("3", 3, "Proceso 3: escapando de la estrella"), ("4", 4, "Proceso 4: enana marron"),
         ("5", 5, "Proceso 5: neutrones"), ("6", 5, "Proceso 6: perdido en la N"), ("7", 1, "Yendo al fleet carrier"),
         ("8", 1, "Aterrizando"), ("9", 1, "Proceso 9: rodeando el planeta")]
def activos(st_): return [a for a, b, c in P.as28_fichas(st_) if c]
for num, pr, fa in CASOS:
    st_ = f("proc" + num, fase=fa, proc=pr)
    ok("proceso " + num, activos(st_) == [num])
    ok("pausa tras " + num, activos(dict(st_, fase="En pausa")) == [num])
    ok("fin " + num, activos(dict(st_, fin=True)) == [])
ok("destino sin proceso", activos(dict(nuevo, fase="Destino alcanzado", proc=1)) == [])
ok("vuelve al 5", activos(dict(nuevo, fase="Proceso 5: neutrones", proc=5)) == ["5"])
ok("sin datos", activos({}) == [] and activos({"fase": None, "proc": None}) == [])
P.cfg["ev"]["asnueve"] = False
ok("apagado = los 5", len(P.as28_fichas(dict(nuevo, proc=2))) == 5); f("apagado", fase="Repostando", proc=2); P.cfg["ev"]["asnueve"] = True
f("cortando", fase="Buscando la estrella para repostar", proc=2, sobre=120, sobre_rep=24, rep_on=True, neu=True)
f("proc9_largo", fase="Proceso 9: rodeando el planeta", proc=1, sobre=120, sobre_rep=24, rep_on=True, neu=True)
for fa, g in (("Proceso 6: perdido en la N", "En la N"), ("Yendo al fleet carrier", "Portanaves"), ("Aterrizando", "Portanaves"),
              ("Proceso 9: rodeando el planeta", "Portanaves"), ("Fleet carrier: en pausa", None), ("Proceso 5: cargando", "En la N")):
    ok("grupo " + fa, P.a12_grupo(fa) == g)
D = {"tipo": "destino", "mot": ""}
for fc, t in ((["T9M-12W", True], "DESTINO ALCANZADO · aterrizado en T9M-12W"), (["T9M-12W", False], "DESTINO ALCANZADO · junto a T9M-12W"),
              (["", False], "DESTINO ALCANZADO · junto a un portanaves"), (None, "DESTINO ALCANZADO"), ("raro", "DESTINO ALCANZADO"), ([1], "DESTINO ALCANZADO")):
    P.AS["st"] = dict(nuevo, fin=True, fc=fc); ok(f"texto {fc}", P.a12_txt(D) == t)
P.AS["st"] = dict(nuevo, fin=True, fc=["T9M-12W", True]); ok("problema igual", "T9M" not in P.a12_txt({"tipo": "problema", "mot": "x"}))
P.AS["st"] = None; ok("sin estado", P.a12_txt(D) == "DESTINO ALCANZADO")
fin("destino", "Eoch Hypai FB-U d4-1"); f("destino_fc", fase="Destino alcanzado", acaba=True, fc=["T9M-12W", True])
av["fin"] = {"dest": "Eoch Hypai FB-U d4-1", "hora": "18:40:02", "seg": 9123}
f("destino_fc_viaje", "viaje", fase="Destino alcanzado", acaba=True, fc=["T9M-12W", True]); av["fin"] = None; av["par"] = None
# pantalla de 480x320 y textos guardados: la misma imagen con y sin
P.AS["st"] = dict(nuevo, fase="Proceso 9: rodeando el planeta", proc=1); P.A14["pr"] = ""
S = pg.Surface((P.W, P.H)); P.view_autosalto(S, d0, 0, T0); pg.image.save(S, os.path.join(out, "pequena.png"))
dif = []
for v in sorted(k for k in P.VIEWS if isinstance(k, int)):
    fotos = []
    for con in (False, False, True, True):
        P.FontProxy.render, P.FontProxy.size = (P._fp_render, P._fp_size) if con else (P._fp_render_v213b, P._fp_size_v213b); P.ui.update(view=v, alert=None, idle_on=False); dict.__setitem__(P.xa, "a", None)
        S = pg.Surface((1280, 800)); P.BIG["w"], P.BIG["h"] = 1280, 800; P.render_big_panel(S); fotos.append(pg.image.tobytes(S, "RGB"))
    n += 1
    if fotos[0] != fotos[1]: print("vista", v, "cambia sola (fondo animado): no vale para comparar"); continue
    if fotos[2] != fotos[1] or fotos[3] != fotos[1]: dif.append(v)
ok(f"textos guardados: imagen distinta en {dif}", not dif)
for i in range(3000): P.lienzo_dibuja(S, lambda L: P.put(L, P.F["num"], f"texto {i} largo", (10, 10)))
ok("tope de memoria", 0 < P.TXC["b"] <= P.TXC_MAX and sum(t.get_pitch() * t.get_height() for t in P.TXC["img"].values()) == P.TXC["b"])
print(f"v2.14: {n} comprobaciones, mal {len(mal)}", mal); print("excepciones:", set(EXC)); os._exit(bool(mal))
