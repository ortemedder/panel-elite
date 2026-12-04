#!/usr/bin/env python3
# Sender v1.0 beta 22 (desde la beta 21), para el panel v2.4b4:
# - FICHA DE LA ESTACIÓN AL PEDIR ATRAQUE: al pedir atraque (DockingRequested / DockingGranted) el journal no trae
#   servicios, facción ni economía. El sender los rellena con lo que ya sabe de esa estación:
#     1) lo que guardó la última vez que atracaste allí (Docked: servicios, facción, economía, gobierno, alianza, distancia)
#     2) si nunca atracaste: lo que da EDSM del sistema al llegar (ya se consultaba para el tipo de estación).
#   El panel lo marca como «DE TU ÚLTIMA VISITA» o «DE EDSM».
# Uso:  python patch_sender_v100b22.py elite_sender.py   (deja una copia elite_sender.py.bak100b21)
import shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8").read()
if 'SENDER_VER = "v1.0b22"' in s:
    sys.exit("Ya estaba aplicado")
if 'SENDER_VER = "v1.0b21"' not in s:
    sys.exit("Este parche es para el sender v1.0b21 (aplica antes patch_sender_v100b21.py)")
shutil.copy(P, P + ".bak100b21")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70])
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b21"', 'SENDER_VER = "v1.0b22"')

# 1) al pedir atraque / concedido: rellenar con la memoria de la estación
rep('''        station.clear(); station.update(status="SOLICITADO", name=e.get("StationName_Localised") or e.get("StationName"), sraw=e.get("StationName"), type=e.get("StationType"), mid=e.get("MarketID"))''',
    '''        station.clear(); station.update(status="SOLICITADO", name=e.get("StationName_Localised") or e.get("StationName"), sraw=e.get("StationName"), type=e.get("StationType"), mid=e.get("MarketID"))
        st_fill(e.get("StationName"))                                                         # v1.0b22''')
rep('''                       gt=iso2epoch(e.get("timestamp")) or time.time())''',
    '''                       gt=iso2epoch(e.get("timestamp")) or time.time())
        st_fill(e.get("StationName"))                                                         # v1.0b22''')

# 2) al atracar: guardar también economía, gobierno, alianza y distancia (y mandarlos en la estación)
rep('''                       economy=e.get("StationEconomy_Localised"), faction=(e.get("StationFaction") or {}).get("Name"))''',
    '''                       economy=e.get("StationEconomy_Localised"), faction=(e.get("StationFaction") or {}).get("Name"),
                       gov=e.get("StationGovernment_Localised"), alle=e.get("StationAllegiance"), src=None)''')
rep('''                    fac=(e.get("StationFaction") or {}).get("Name") if ev == "Docked" else None)''',
    '''                    fac=(e.get("StationFaction") or {}).get("Name") if ev == "Docked" else None,
                    eco=e.get("StationEconomy_Localised") if ev == "Docked" else None,
                    gov=e.get("StationGovernment_Localised") if ev == "Docked" else None,
                    alle=e.get("StationAllegiance") if ev == "Docked" else None,
                    dist=e.get("DistFromStarLS") if ev == "Docked" else None,
                    src="dock" if ev == "Docked" else None)''')

# 3) EDSM del sistema: guardar servicios, economía, gobierno, alianza y distancia si no hay nada mejor
rep('''        old = _stmem().get((x.get("name") or "").lower()) or {}
        if (typ and not old.get("type")) or (fac and not old.get("fac")):
            st_remember(x.get("name"), type=old.get("type") or typ, fac=old.get("fac") or fac)''',
    '''        old = _stmem().get((x.get("name") or "").lower()) or {}
        if (typ and not old.get("type")) or (fac and not old.get("fac")):
            st_remember(x.get("name"), type=old.get("type") or typ, fac=old.get("fac") or fac)
        if not old.get("services") or old.get("src") == "edsm":                               # v1.0b22
            try:
                st_remember(x.get("name"), **edsm_st_extra(x))
            except Exception:
                pass''')

rep('''def fetch_st_types(system):''',
    '''# ---------- v1.0b22: ficha de la estación al pedir atraque ----------
EDSM_SERV = {"refuel": "refuel", "repair": "repair", "restock": "rearm", "black market": "blackmarket",
             "interstellar factors contact": "facilitator", "material trader": "materialtrader",
             "technology broker": "techBroker", "missions": "missions", "search and rescue": "searchrescue",
             "tuning": "tuning", "vista genomics": "vistagenomics", "universal cartographics": "exploration"}
EDSM_ES = {"Agriculture": "Agricultura", "Extraction": "Extracción", "Refinery": "Refinería", "Industrial": "Industrial",
           "High Tech": "Alta tecnología", "Military": "Militar", "Tourism": "Turismo", "Service": "Servicios",
           "Colony": "Colonia", "Terraforming": "Terraformación", "Prison": "Prisión", "Damaged": "Dañada",
           "Rescue": "Rescate", "Repair": "Reparación", "Carrier": "Portanaves", "None": "",
           "Anarchy": "Anarquía", "Communism": "Comunismo", "Confederacy": "Confederación", "Cooperative": "Cooperativa",
           "Corporate": "Corporativo", "Democracy": "Democracia", "Dictatorship": "Dictadura", "Feudal": "Feudal",
           "Patronage": "Patrocinio", "Prison colony": "Colonia penal", "Theocracy": "Teocracia"}

def edsm_st_extra(x):
    srv = [EDSM_SERV[o.lower()] for o in (x.get("otherServices") or []) if o.lower() in EDSM_SERV]
    if x.get("haveMarket"): srv.append("commodities")
    if x.get("haveShipyard"): srv.append("shipyard")
    if x.get("haveOutfitting"): srv.append("outfitting")
    eco, gov = x.get("economy"), x.get("government")
    return {"services": srv, "eco": EDSM_ES.get(eco, eco), "gov": EDSM_ES.get(gov, gov),
            "alle": x.get("allegiance"), "dist": x.get("distanceToArrival"), "src": "edsm"}

def st_fill(name):
    """Al pedir atraque: servicios, facción, economía... de la última visita o de EDSM."""
    m = _stmem().get((name or "").lower()) or {}
    if not m.get("services") and not m.get("fac"):
        return
    station.update(services=m.get("services") or [], faction=m.get("fac"), economy=m.get("eco"), gov=m.get("gov"),
                   alle=m.get("alle"), dist=m.get("dist"), src=m.get("src") or "dock")

def fetch_st_types(system):''')
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b22")
