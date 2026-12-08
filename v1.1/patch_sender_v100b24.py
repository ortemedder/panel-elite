#!/usr/bin/env python3
# Sender v1.0 beta 24 (desde la beta 23), para el panel v2.6:
# - PLANETAS DEL SISTEMA (paquete «sysbio»): cada planeta del sistema actual con sus señales (BIO, MINERÍA,
#   GEO, HUMANAS, THARGOIDES, GUARDIANES, OTRAS), primera pisada (x5), gravedad, temperatura, atmósfera,
#   volcanismo, los 3 materiales principales, los géneros biológicos (con los ya analizados) y el valor
#   estimado de la biología. Solo se envía cuando cambia (como las órbitas).
# Uso:  python patch_sender_v100b24.py elite_sender.py   (deja una copia elite_sender.py.bak100b23)
import shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8").read()
if 'SENDER_VER = "v1.0b24"' in s:
    sys.exit("Ya estaba aplicado")
if 'SENDER_VER = "v1.0b23"' not in s:
    sys.exit("Este parche es para el sender v1.0b23 (aplica antes patch_sender_v100b23.py)")
shutil.copy(P, P + ".bak100b23")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70])
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b23"', 'SENDER_VER = "v1.0b24"')
rep('"naves", "viajes")', '"naves", "viajes", "sysbio")')
rep('''            handle_sysinfo(e)
''', '''            handle_sysinfo(e)
            handle_sysbio(e)                                   # v1.0b24
''')
rep('"bio": bio_pkt(st), ', '"bio": bio_pkt(st), "sysbio": sysbio_pkt(), ')
rep('''print("Sender", SENDER_VER)
''', r'''# ---------- v1.0b24: PLANETAS DEL SISTEMA (señales, bio, minería, gravedad, atmósfera, materiales) ----------
SB = {"gen": {}, "ver": 0, "cache": None, "cver": -1}
SB_EV = {"Scan", "FSSBodySignals", "SAASignalsFound", "ScanOrganic", "SAAScanComplete", "FSDJump", "Location",
         "CarrierJump", "SellOrganicData", "Died", "FSSDiscoveryScan", "FSSAllBodiesFound"}
SB_GEN = {"Aleoids": "Aleoida", "Bacterial": "Bacterium", "Cactoid": "Cactoida", "Clypeus": "Clypeus",
          "Conchas": "Concha", "Electricae": "Electricae", "Fonticulus": "Fonticulua", "Shrubs": "Frutexa",
          "Fumerolas": "Fumerola", "Fungoids": "Fungoida", "Osseus": "Osseus", "Recepta": "Recepta",
          "Stratum": "Stratum", "Tubus": "Tubus", "Tussocks": "Tussock"}
SB_GEN_OTRO = 1600000          # géneros sin tabla (árboles cerebro, anémonas, cristales...): valor aproximado
SB_MAT = {"carbon": ("carbono", 1), "iron": ("hierro", 1), "nickel": ("níquel", 1), "phosphorus": ("fósforo", 1),
          "sulphur": ("azufre", 1), "lead": ("plomo", 1), "rhenium": ("renio", 1),
          "chromium": ("cromo", 2), "germanium": ("germanio", 2), "manganese": ("manganeso", 2),
          "vanadium": ("vanadio", 2), "zinc": ("zinc", 2), "zirconium": ("circonio", 2), "arsenic": ("arsénico", 2),
          "boron": ("boro", 3), "cadmium": ("cadmio", 3), "mercury": ("mercurio", 3), "molybdenum": ("molibdeno", 3),
          "niobium": ("niobio", 3), "tin": ("estaño", 3), "tungsten": ("wolframio", 3),
          "antimony": ("antimonio", 4), "polonium": ("polonio", 4), "ruthenium": ("rutenio", 4),
          "technetium": ("tecnecio", 4), "tellurium": ("telurio", 4), "yttrium": ("itrio", 4), "selenium": ("selenio", 4)}
SB_GAS = [("sulphur dioxide", "dióxido de azufre"), ("carbon dioxide", "CO2"), ("ammonia", "amoníaco"),
          ("methane", "metano"), ("nitrogen", "nitrógeno"), ("oxygen", "oxígeno"), ("argon", "argón"),
          ("neon", "neón"), ("helium", "helio"), ("water", "agua"), ("silicate vapour", "vapor de silicato"),
          ("metallic vapour", "vapor metálico"), ("hydrogen", "hidrógeno")]

def _sb_gen_val(key):
    pref = SB_GEN.get(key)
    if not pref:
        return SB_GEN_OTRO, SB_GEN_OTRO, SB_GEN_OTRO
    vs = []
    for k, v in BIO_VALUES.items():
        if k.split()[0] == pref:
            vs.append(bio_learned.get(k.lower(), v))
    if not vs:
        return SB_GEN_OTRO, SB_GEN_OTRO, SB_GEN_OTRO
    return sum(vs) / len(vs), min(vs), max(vs)

def _sb_gas(txt):
    t = (txt or "").lower()
    for en, es in SB_GAS:
        if en in t:
            return es
    return t.replace("atmosphere", "").replace("rich", "").strip()

def sb_atm(e):
    a = (e.get("Atmosphere") or "").lower()
    if not a or a == "none":
        return "sin atmósfera"
    adj = " ".join(x for x in ("caliente" if "hot" in a else "", "fina" if "thin" in a else "",
                               "densa" if "thick" in a else "") if x)
    return (adj + " de " if adj else "") + _sb_gas(e.get("AtmosphereType") or a)

def sb_vol(e):
    v = (e.get("Volcanism") or "").lower()
    if not v or v == "no volcanism":
        return "sin volcanismo"
    tipo = "géiseres" if "geyser" in v else "magma" if "magma" in v else "volcanismo"
    mag = " (mayor)" if "major" in v else " (menor)" if "minor" in v else ""
    return f"{tipo} de {_sb_gas(v)}{mag}"

def _sb_tipo(t, loc):
    t, l = (t or "").lower(), (loc or "").lower()
    if "biological" in t: return "bio"
    if "geological" in t: return "geo"
    if "human" in t: return "hum"
    if "thargoid" in t: return "tg"
    if "guardian" in t: return "gd"
    if "other" in t: return "otr"
    return "min"                       # ubicaciones de minería planetaria (Rhino) y lo que no se conoce

def handle_sysbio(e):
    ev = e.get("event")
    if ev in ("FSSBodySignals", "SAASignalsFound") and e.get("Genuses") and e.get("BodyName"):
        SB["gen"][e["BodyName"]] = [[g.get("Genus_Localised") or g.get("Genus"),
                                     (g.get("Genus") or "").replace("$Codex_Ent_", "").replace("_Genus_Name;", "")]
                                    for g in e["Genuses"]]
    if ev in SB_EV:
        SB["ver"] += 1

def sysbio_pkt():
    if SB["cver"] == SB["ver"] and SB["cache"] is not None:
        return SB["cache"]
    system = explo.get("system") or ""
    raws = {n: b["raw"] for n, b in explo["bodies"].items() if "PlanetClass" in (b.get("raw") or {})}
    names = set(raws)
    for n in list(planet_sig) + list(bio["signals"]):
        if system and n.startswith(system) and not n.endswith(" Ring"):
            names.add(n)
    out = []
    for n in names:
        e = raws.get(n) or {}
        b = explo["bodies"].get(n) or {}
        sg = {}
        for loc, c, t in planet_sig.get(n, []):
            k = _sb_tipo(t, loc)
            sg[k] = sg.get(k, 0) + (c or 0)
        if bio["signals"].get(n) and not sg.get("bio"):
            sg["bio"] = bio["signals"][n]
        if not sg and not e.get("Landable"):
            continue
        x5 = bio["footfall"].get(n) is False or e.get("WasFootfalled") is False
        done = sorted(bio["done"].get(n, []))
        gens, tot = [], 0
        for loc, key in SB["gen"].get(n) or [[g, ""] for g in bio["genuses"].get(n, [])]:
            avg, lo, hi = _sb_gen_val(key)
            k5 = 5 if x5 else 1
            gens.append([loc, round(avg * k5), round(lo * k5), round(hi * k5)])
            tot += avg * k5
        mats = []
        for m in sorted(e.get("Materials") or [], key=lambda m: -(m.get("Percent") or 0))[:3]:
            nm = (m.get("Name") or "").lower()
            es, gr = SB_MAT.get(nm, (m.get("Name_Localised") or nm, 0))
            mats.append([es, round(m.get("Percent") or 0, 1), gr])
        out.append({"n": n, "d": round(e.get("DistanceFromArrivalLS") or b.get("dist") or 0), "s": sg, "x5": x5,
                    "fd": e.get("WasDiscovered") is False, "map": bool(b.get("mapped")), "land": e.get("Landable"),
                    "g": round(e["SurfaceGravity"] / 9.80665, 2) if e.get("SurfaceGravity") else None,
                    "t": round(e["SurfaceTemperature"]) if e.get("SurfaceTemperature") else None,
                    "atm": sb_atm(e) if e else "", "vol": sb_vol(e) if e else "", "mat": mats,
                    "gen": gens, "done": done, "v": round(tot), "cls": b.get("cls", "")})
    out.sort(key=lambda p: p["d"])
    SB["cache"] = {"system": system, "list": out[:60]}
    SB["cver"] = SB["ver"]
    return SB["cache"]

print("Sender", SENDER_VER)
''')
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b24")
