#!/usr/bin/env python3
"""Capturas de la v2.13 (HOTSPOTS). Uso: python3 capturar_hotspots_v213.py PANEL.py SALIDA [hotspots.db]
Sin hotspots.db usa una base inventada con el formato de la de EliteMining (la de verdad no va en nuestro GitHub)."""
import os, sys, random, shutil, sqlite3, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); ARGS = list(sys.argv)
import cargar, capturar_hdmi_b10 as hdmi

def base_falsa(ruta, n=700, semilla=5):
    """Una user_data.db como la de EliteMining, con sistemas inventados alrededor de (-10, 0, -90)."""
    r = random.Random(semilla)
    c = sqlite3.connect(ruta)
    c.execute("""CREATE TABLE hotspot_data (id INTEGER PRIMARY KEY AUTOINCREMENT, system_name TEXT NOT NULL, body_name TEXT NOT NULL,
        material_name TEXT NOT NULL, hotspot_count INTEGER NOT NULL, scan_date TEXT NOT NULL, system_address INTEGER, body_id INTEGER,
        x_coord REAL, y_coord REAL, z_coord REAL, coord_source TEXT, ring_type TEXT, ls_distance REAL, reserve_level INTEGER,
        data_source TEXT, inner_radius REAL, outer_radius REAL, ring_mass REAL, overlap_tag TEXT, res_tag TEXT,
        UNIQUE(system_name, body_name, material_name))""")
    MET, ROC, ICE = ["Platinum", "Painite"], ["Monazite", "Serendibite", "Alexandrite", "Benitoite", "Musgravite", "Rhodplumsite"], \
        ["Low Temperature Diamonds", "Tritium", "Bromellite", "Void Opals", "Grandidierite", "Alexandrite"]
    for i in range(n):
        sis = f"{r.choice(['Prueba', 'Ensayo', 'Wregoe', 'Synuefe', 'Col 999 Sector'])} {chr(65 + i % 26)}{chr(65 + i // 26 % 26)}-{chr(65 + i % 7)} c{i % 17}-{i}"
        p = [r.gauss(-10, 60), r.gauss(0, 30), r.gauss(-90, 60)] if i % 9 else [None] * 3
        for an in r.sample(["1 A", "2 A", "3 B", "AB 4 A", "5 a A"], r.randint(1, 3)):
            t, M = r.choice([("Metallic", MET + ROC[:1]), ("Metal Rich", MET + ROC[1:3]), ("Rocky", ROC), ("Icy", ICE)])
            for m in r.sample(M, r.randint(1, len(M))):
                c.execute("INSERT INTO hotspot_data (system_name, body_name, material_name, hotspot_count, scan_date, x_coord, y_coord, z_coord, "
                          "ring_type, ls_distance, reserve_level, overlap_tag, res_tag) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (sis, an + " Ring", m, r.choice([1, 1, 2, 3, 5]), r.choice(["2025-10-01", "2026-07-10T16:39:37.292493Z"]), *p, t,
                           round(r.uniform(20, 9000), 1), r.choice(["Pristine", "Major", "Common", None, 0.0424789, "-"]),
                           r.choices([None, "2x", "3x"], (90, 8, 2))[0], r.choices([None, "Hazardous", "High", "Low", "Hazardous, Normal"], (86, 5, 5, 2, 2))[0]))
    c.commit(); c.close()

def anillo(d, sis, pl, an, rings, reserva="PRÍSTINAS"):
    d.update(system=sis, body=f"{sis} {pl} {an} Ring", rings={"planet": f"{sis} {pl}", "reserve": reserva, "signals": [], "rings": rings,
                                                            "here": f"{sis} {pl} {an} Ring"})

def capturar(panel, salida, real=None):
    P = cargar.cargar(panel); pg, T0 = P.pygame, cargar.C.T0
    os.makedirs(salida, exist_ok=True)
    P.hs_al_dia = lambda: None                             # nada de internet en las capturas
    os.makedirs(os.path.dirname(P.HS_DB), exist_ok=True)
    if real:
        shutil.copy(real, P.HS_DB)
    else:
        P.HS_MIN_FILAS = 100
        tmp = os.path.join(salida, "falsa.db"); base_falsa(tmp); P.hs_convierte(tmp, P.HS_DB, "x"); os.remove(tmp)
    P.HS["base"] = P.hs_abre(); P.HS["mios"] = {}; P.hs_cambio()
    d = hdmi.datos_b10(P); d["starpos"] = [-10.0, 0.0, -90.0]; d["system"] = "Sistema de prueba"; d["rings"] = {}; d["body"] = ""
    d["mining"] = {"last": {"content": "Contenido de material: Alto", "motherlode": None, "remaining": 100.0, "mats":
                            [["Platino", 38.4], ["Paladio", 12.1], ["Oro", 6.7], ["Osmio", 3.2]]}, "refined": {"Platino": 9, "Paladio": 2},
                   "limpets": 38, "prospectors": 3, "collectors": 2, "t0": T0 - 1500, "t1": T0 - 30}
    d["cargo"] = [["Platino", 9], ["Paladio", 2], ["Drones", 38]]; d["cargocap"] = 256
    P.state["data"] = d; P.state["rx"] = T0
    def espera():
        for _ in range(200):
            if P.HS["pk"] == P.HS["rk"] and P.HS["pk"]: return
            time.sleep(0.02)
    def foto(nom, v=240, tams=((1280, 800), (960, 600)), aviso=False):
        for tam in tams:
            P.BIG["w"], P.BIG["h"] = tam; S = pg.Surface(tam)
            P.ui.update(view=v, alert=None, idle_on=False); P.ui["shipcard"] = 0
            if not aviso: P.xa["a"] = None
            for _ in range(2):
                P.lienzo_dibuja(S, P.lz_xa, T0) if aviso else P.lienzo_dibuja(S, P.lz_panel_dibuja, v, d, d.get("Flags", 0), T0, True)
                if v == 240 and not aviso: espera()
            pg.image.save(S, os.path.join(salida, f"{nom}_{tam[0]}.png"))
    def chica(nom, v=240):
        S = pg.Surface((P.W, P.H)); P.ui.update(start=0, idle_skip=T0 + 1e6, view=v, alert=None, idle_on=False); P.xa["a"] = None
        for _ in range(2):
            P.render(S); espera()
        pg.image.save(S, os.path.join(salida, f"{nom}_480.png"))
    def pon(m, modo="", pg_=0): P.cfg.update(hsmin=m, hsmodo=modo); P.HS["pg"] = pg_
    pon(0); foto("240_platino"); chica("240_platino")
    pon(1, "ov"); foto("240_painita_overlap"); chica("240_painita_overlap")
    pon(None, "res"); foto("240_cualquiera_res"); pon(None); foto("240_cualquiera")
    P.HS["casa"] = {"Prueba uno": (0.0, 0.0, -100.0), "Prueba dos": (-20.0, 5.0, -80.0)} if not real else P.HS["casa"]
    if real:
        import json
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos_prueba", "faccion.json"), encoding="utf-8") as fh:
            P.FACD["data"] = json.load(fh)
        P.hs_cdsn_mira()
    pon(0, "cdsn"); foto("240_cdsn"); pon(2, "", 1); foto("240_diamantes_pag2")
    P.HS["cop"] = ((P.HS["res"][8] if len(P.HS["res"]) > 8 else P.HS["res"][0])[1]["sis"], T0 - 5); foto("240_copiado")
    pon(7, "ov"); foto("240_vacio"); chica("240_vacio")
    # en un anillo de la base que no has sondeado: aviso, YACIMIENTOS y MINERÍA
    r = next(x[1] for x in P.hs_buscar(0, "", (-10.0, 0.0, -90.0), 60) if len(x[1]["min"]) >= 3 and x[1]["min"][0][0] >= 2)
    pl, _, a_ = r["an"].rpartition(" ")
    anillo(d, r["sis"], pl, a_, [[a_ + " Ring", "METÁLICO", None], ["C Ring", "ROCOSO", [["Monazite", 2], ["Alejandrita", 1]]]])
    P.HS["aqui"] = ""; P.hs_paquete(d); time.sleep(0.5); P.hs_paquete(d)
    for _ in range(100):
        if P.xa["a"]: break
        time.sleep(0.05)
    foto("aviso_anillo", aviso=True); foto("10_mineria", 10); foto("74_yacimientos", 74); chica("74_yacimientos", 74)
    import capturar_mineria_v22 as CM
    m2 = CM.ast(P); m2.update(system=d["system"], body=d["body"], rings=d["rings"], starpos=d["starpos"])
    P.cfg["mina2"] = "2"; P.MH.update(sig=None, ref=None, ast=[], log=[]); S = CM.CC.preparar(P, m2, (1280, 800)); CM.pintar(P, S, m2, T0)
    for i in range(1, 7):                                  # prospectando, como en capturar_mineria_v22
        t = T0 + 90 * i; P.time.time = (lambda tt: (lambda: tt))(t)
        m2["mining"].update(last=dict(d["mining"]["last"], mats=[[n_, v_ / (7 - i)] for n_, v_ in d["mining"]["last"]["mats"]], motherlode="Platino" if i == 6 else None),
                            refined={"Platino": 2 * i, "Paladio": i}, prospectors=i, collectors=2 * i, t0=T0 - 600, t1=t)
        CM.pintar(P, S, m2, t)
    CM.pintar(P, S, m2, t + 12); pg.image.save(S, os.path.join(salida, "asteroides_1280.png")); P.time.time = lambda: T0; P.cfg["hdmi"] = "panel"
    anillo(d, "Sistema de prueba", "9", "A", [["A Ring", "HELADO", None]]); P.state["data"] = d; P.hs_paquete(d); time.sleep(0.5); P.hs_paquete(d)
    foto("10_sin_datos", 10); foto("74_sin_datos", 74)
    # la base: bajando, sin conexión y apagada
    P.HS.update(base=None, mios={}, cdsn={}, fase="BAJANDO", pct=43); P.hs_cambio(); pon(0); foto("240_bajando"); chica("240_bajando")
    P.HS.update(fase="", err="sin conexión con GitHub"); foto("240_sin_conexion")
    P.HS["cdsn_de"] = None; P.hs_cdsn_mira(); foto("240_sin_conexion_con_cdsn"); chica("240_sin_conexion_con_cdsn")
    P.cfg.setdefault("ev", {})["hotspots"] = False; foto("240_apagado"); foto("10_apagado", 10); P.cfg["ev"]["hotspots"] = True
    print("ok")

if __name__ == "__main__":
    capturar(os.path.abspath(ARGS[1]), os.path.abspath(ARGS[2]), os.path.abspath(ARGS[3]) if len(ARGS) > 3 else None)
    os._exit(0)
