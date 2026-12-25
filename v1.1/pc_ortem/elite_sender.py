# Envia el estado de Elite Dangerous a la Raspberry Pi por UDP
# (Status.json, Journal, NavRoute.json y Cargo.json)
# Ejecutar en el PC de juego (Windows):  python elite_sender.py
import sys, json, socket, time, glob, os, calendar, traceback, threading, urllib.request, urllib.parse, math, zlib

PI_IP = "AUTO"           # AUTO = busca la Pi sola; para fijarla, su IP entre comillas: "192.168.1.183"
PI_CASAS = ["192.168.1.183", "192.168.0.94"]   # IPs conocidas de la Pi: con AUTO empieza por la que sea de la red de este PC
PORT = 5005
EDMC_AUTO = True         # v1.0b19: abrir EDMarketConnector (Inara) al arrancar el juego si no está abierto
EDMC_EXE = ""              # vacío = lo busco solo; si no, la ruta, p. ej. r"D:\Juegos\EDMarketConnector\EDMarketConnector.exe"
DIR = os.path.expanduser(r"~\Saved Games\Frontier Developments\Elite Dangerous")
MISSION_DAYS = 30          # dias de journal que se leen al arrancar para recuperar misiones

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# v0.86b: usar IPv4 para EDSM e Inara (en algunas conexiones el IPv6 esta roto y todo se queda esperando)
_orig_gai = socket.getaddrinfo
def _gai4(host, *a, **k):
    res = _orig_gai(host, *a, **k)
    v4 = [r for r in res if r[0] == socket.AF_INET]
    return v4 or res
socket.getaddrinfo = _gai4
info = {"system": "", "fuelcap": None, "cargocap": None, "mode": None,
        "nav": {"target": None, "star": None, "jumps": None, "last": None}}
route = []          # [(sistema, clase)]
missions = {}       # id -> [nombre, destino, expira_epoch]
cargo = []          # [(nombre, cantidad)]
cargo_mtime = 0
target = None       # ficha del objetivo fijado
fighter = {"state": None, "pilot": None}
jfile, jpos = None, 0

# ---- exploracion / estacion / mineria / sesion ----
explo = {"system": None, "total": None, "fss": None, "bodies": {}, "bary": {}}   # cuerpos del sistema actual
unsold = {}         # BodyName -> valor aprox. de datos sin vender
station = {}
mining = {"last": None, "refined": {}, "prospectors": 0, "collectors": 0, "limpets": None}
sess = {}

def sess_snap():
    sess["snap"] = {"earn": dict(sess.get("earn") or {}), "jumps": sess.get("jumps", 0), "ly": sess.get("ly", 0),
                    "ref": sum((mining.get("refined") or {}).values()), "t": sess.get("seg") or time.time()}

def sess_end_vals():
    """Lo de esta partida: lo del dia menos lo que habia al cargarla."""
    sn = sess.get("snap") or {}
    e0, ea = sn.get("earn") or {}, sess.get("earn") or {}
    d = {k: ea.get(k, 0) - e0.get(k, 0) for k in ea}
    return (round(sum(d.values())), round(max(0, (sess.get("lastts") or time.time()) - (sn.get("t") or sess.get("seg") or sess.get("start") or time.time()))),
            sess.get("jumps", 0) - sn.get("jumps", 0), round(sess.get("ly", 0) - sn.get("ly", 0)), round(d.get("explo", 0)),
            round(d.get("bio", 0)), round(d.get("trade", 0)), round(d.get("bounty", 0)),
            sum((mining.get("refined") or {}).values()) - sn.get("ref", 0))

def new_session(e=None, force=False):
    ts_ = iso2epoch((e or {}).get("timestamp")) or time.time()
    day_ = time.strftime("%Y%m%d", time.localtime(ts_))
    if sess and sess.get("day") == day_ and not force:
        # mismo dia: se sigue sumando; se cierra el tramo de juego anterior (si el juego se cerro sin Shutdown)
        if sess.get("seg"):
            sess["play"] = sess.get("play", 0) + max(0, (sess.get("lastts") or ts_) - sess["seg"])
        sess["seg"] = ts_; sess["lastts"] = ts_
        sess_snap()
        return
    sess.clear()
    sess.update(day=day_, play=0, seg=ts_, lastts=ts_, snap={"earn": {}, "jumps": 0, "ly": 0, "ref": 0, "t": ts_})
    sess.update(start=ts_, credits0=(e or {}).get("Credits"),
                jumps=0, ly=0.0, kills=0, deaths=0, pending=0, pending_n=0,
                earn={"bounty": 0, "trade": 0, "explo": 0, "missions": 0, "bio": 0})
    mining.update(last=None, refined={}, prospectors=0, collectors=0)

WHITE_DWARFS = {"D", "DA", "DAB", "DAO", "DAZ", "DAV", "DB", "DBZ", "DBV", "DO", "DOV", "DQ", "DC", "DCV", "DX"}

def body_value(e, mapped=False):
    """Valor aproximado de los datos de un cuerpo (formula de la comunidad, 3.3+)."""
    first = e.get("WasDiscovered") is False
    if "StarType" in e:
        st = e["StarType"]
        k = 14057 if st in WHITE_DWARFS else 22628 if st in ("N", "H", "SupermassiveBlackHole") else 1200
        return (k + e.get("StellarMass", 1) * k / 66.25) * (2.6 if first else 1)
    pc, tf = e.get("PlanetClass", ""), e.get("TerraformState") == "Terraformable"
    if pc == "Metal rich body": k = 21790 + (65631 if tf else 0)
    elif pc == "Ammonia world": k = 96932
    elif pc in ("Earthlike body", "Water world"): k = 64831 + (116295 if tf else 0)
    elif pc == "High metal content body": k = 9654 + (100677 if tf else 0)
    elif pc == "Sudarsky class I gas giant": k = 1656
    elif pc == "Sudarsky class II gas giant": k = 9654
    else: k = 300 + (93328 if tf else 0)
    v = max(500, k + k * 0.56591828 * e.get("MassEM", 1) ** 0.2)
    if mapped:
        v *= 3.699622554 if e.get("WasMapped") is False else 3.3333333
        v += max(v * 0.3, 555)          # bonificacion de Odyssey
    return v * (2.6 if first else 1)

def body_label(e):
    st = e.get("StarType")
    if st:
        return ("ESTRELLA NEUTRONES" if st == "N" else "AGUJERO NEGRO" if st in ("H", "SupermassiveBlackHole")
                else "ENANA BLANCA" if st in WHITE_DWARFS else f"ESTRELLA {st}")
    pc = e.get("PlanetClass", "")
    lab = {"Earthlike body": "TIPO TIERRA", "Water world": "MUNDO DE AGUA", "Ammonia world": "AMONÍACO",
           "Metal rich body": "RICO EN METAL", "High metal content body": "ALTO METAL", "Icy body": "HIELO",
           "Rocky body": "ROCOSO", "Rocky ice body": "ROCA/HIELO"}.get(pc, "GIGANTE GAS" if "gas giant" in pc.lower() else pc.upper())
    return lab + (" TERRAF." if e.get("TerraformState") == "Terraformable" else "")

def interesting(b):
    return b["cls"] in ("TIPO TIERRA", "MUNDO DE AGUA", "AMONÍACO") or "TERRAF." in b["cls"] or b["value"] > 400000

def handle_extra(e):
    ev = e.get("event")
    if ev in ("Location", "FSDJump", "CarrierJump") and e.get("StarSystem"):
        if e["StarSystem"] != explo["system"]:
            explo.update(system=e["StarSystem"], total=None, fss=None, bodies={}, bary={})
        if ev == "FSDJump":
            station.clear()
            if sess:
                sess["jumps"] += 1; sess["ly"] += e.get("JumpDist", 0)
        if e.get("Docked"):
            station.update(status="ATRACADO", name=e.get("StationName"), type=e.get("StationType"))
    elif ev == "FSSDiscoveryScan":
        explo["total"], explo["fss"] = e.get("BodyCount"), e.get("Progress")
    elif ev == "FSSAllBodiesFound":
        explo["fss"] = 1.0; explo["total"] = e.get("Count", explo["total"])
    elif ev == "ScanBaryCentre" and e.get("StarSystem") == explo["system"]:
        explo["bary"][e.get("BodyID")] = e
    elif ev == "Scan" and ("StarType" in e or "PlanetClass" in e):
        name = e.get("BodyName", "?")
        old = explo["bodies"].get(name, {})
        b = {"name": name, "cls": body_label(e), "dist": e.get("DistanceFromArrivalLS", 0),
             "first": e.get("WasDiscovered") is False, "mapped": old.get("mapped", False), "raw": e}
        b["value"] = body_value(e, b["mapped"])
        explo["bodies"][name] = b; unsold[name] = b["value"]
    elif ev == "SAAScanComplete":
        b = explo["bodies"].get(e.get("BodyName"))
        if b:
            b["mapped"] = True; b["value"] = body_value(b["raw"], True); unsold[b["name"]] = b["value"]
    elif ev in ("SellExplorationData", "MultiSellExplorationData"):
        systems = e.get("Systems") or [d.get("SystemName", "") for d in e.get("Discovered") or []]
        vend = []
        for sysname in systems:
            v_ = 0
            for k in [k for k in unsold if k.startswith(sysname)]:
                v_ += unsold.pop(k) or 0
            vend.append(f"{sysname.replace('|', ' ').replace(';', ' ')}:{int(v_)}")
        if LIVE[0] and systems:                             # v1.0b20: DATOS VENDIDOS
            note("datavend", f"{len(systems)}|{int(e.get('TotalEarnings', 0))}|{int(e.get('Bonus', 0))}|" + ";".join(vend[:40]))
        if sess:
            sess["earn"]["explo"] += e.get("TotalEarnings", 0)
    elif ev == "Died":
        unsold.clear()
        if sess: sess["deaths"] += 1
    # estacion
    elif ev == "DockingRequested":
        station.clear(); station.update(status="SOLICITADO", name=e.get("StationName_Localised") or e.get("StationName"), sraw=e.get("StationName"), type=e.get("StationType"), mid=e.get("MarketID"))
        st_fill(e.get("StationName"))                                                         # v1.0b22
    elif ev == "DockingGranted":
        station.update(status="CONCEDIDO", pad=e.get("LandingPad"), name=e.get("StationName_Localised") or e.get("StationName"), sraw=e.get("StationName"), type=e.get("StationType"), mid=e.get("MarketID"),
                       gt=iso2epoch(e.get("timestamp")) or time.time())
        st_fill(e.get("StationName"))                                                         # v1.0b22
    elif ev == "DockingDenied":
        station.update(status="DENEGADO", reason=e.get("Reason"), name=e.get("StationName"), type=e.get("StationType"))
    elif ev in ("DockingTimeout", "DockingCancelled"):
        station.update(status="CADUCADO" if ev == "DockingTimeout" else "CANCELADO", pad=None)
    elif ev == "Docked":
        station.update(status="ATRACADO", name=e.get("StationName_Localised") or e.get("StationName"), sraw=e.get("StationName"),
                       type=e.get("StationType"), mid=e.get("MarketID"),
                       services=e.get("StationServices") or [], dist=e.get("DistFromStarLS"),
                       economy=e.get("StationEconomy_Localised"), faction=(e.get("StationFaction") or {}).get("Name"),
                       gov=e.get("StationGovernment_Localised"), alle=e.get("StationAllegiance"), src=None)
    elif ev == "Undocked":
        station.update(status="DESPEGADO", pad=None)
    # mineria
    elif ev == "ProspectedAsteroid":
        mining["last"] = {"content": e.get("Content_Localised") or e.get("Content"),
                          "motherlode": e.get("MotherlodeMaterial_Localised") or e.get("MotherlodeMaterial"),
                          "remaining": e.get("Remaining"),
                          "mats": [[m.get("Name_Localised") or m.get("Name", "?").capitalize(), m.get("Proportion", 0)]
                                   for m in sorted(e.get("Materials") or [], key=lambda m: -m.get("Proportion", 0))][:5]}
    elif ev == "MiningRefined":
        t = e.get("Type_Localised") or e.get("Type", "?")
        mining["refined"][t] = mining["refined"].get(t, 0) + 1
    elif ev == "LaunchDrone":
        if e.get("Type") == "Prospector": mining["prospectors"] += 1
        elif e.get("Type") == "Collection": mining["collectors"] += 1
    # sesion
    elif ev == "LoadGame":
        new_session(e)
    elif sess and ev in ("Bounty", "FactionKillBond"):
        sess["kills"] += 1
        if is_foot():
            sess["kfoot"] = sess.get("kfoot", 0) + 1
    elif sess and ev == "RedeemVoucher":
        sess["earn"]["bounty"] += e.get("Amount", 0)
    elif sess and ev == "MarketSell":
        sess["earn"]["trade"] += e.get("TotalSale", 0) - e.get("AvgPricePaid", 0) * e.get("Count", 0)
    elif sess and ev == "MissionCompleted":
        sess["earn"]["missions"] += e.get("Reward", 0)
    elif sess and ev == "SellOrganicData":
        sess["earn"]["bio"] += sum(b.get("Value", 0) + b.get("Bonus", 0) for b in e.get("BioData") or [])

# ---- xenobiologia (menu 7.3) ----
BIO_RANGE = {"Aleoids": 150, "Bacterial": 500, "Cactoid": 300, "Clypeus": 150, "Conchas": 150,
             "Electricae": 1000, "Fonticulus": 500, "Shrubs": 150, "Fumerolas": 100, "Fungoids": 300,
             "Osseus": 800, "Recepta": 150, "Stratum": 500, "Tubus": 800, "Tussocks": 200}
BIO_VALUES = {  # valores base aproximados (comunidad); se corrigen solos con tus ventas reales
    "Aleoida Arcus": 7252500, "Aleoida Coronamus": 6284600, "Aleoida Gravis": 12934900, "Aleoida Laminiae": 3385200,
    "Aleoida Spica": 3385200, "Bacterium Acies": 1000000, "Bacterium Alcyoneum": 1658500, "Bacterium Aurasus": 1000000,
    "Bacterium Bullaris": 1152500, "Bacterium Cerbrus": 1689800, "Bacterium Informem": 8418000,
    "Bacterium Nebulus": 5289900, "Bacterium Omentum": 4638900, "Bacterium Scopulum": 4934500, "Bacterium Tela": 1949000,
    "Bacterium Verrata": 3897000, "Bacterium Vesicula": 1000000, "Bacterium Volu": 7774700,
    "Cactoida Cortexum": 3667600, "Cactoida Lapis": 2483600, "Cactoida Peperatis": 2483600,
    "Cactoida Pullulanta": 3667600, "Cactoida Vermis": 16202800, "Clypeus Lacrimam": 8418000,
    "Clypeus Margaritus": 11873200, "Clypeus Speculumi": 16202800, "Concha Aureolas": 7774700,
    "Concha Biconcavis": 16777100, "Concha Labiata": 2352400, "Concha Renibus": 4572400, "Electricae Pluma": 6284600,
    "Electricae Radialem": 6284600, "Fonticulua Campestris": 1000000, "Fonticulua Digitos": 1804100,
    "Fonticulua Fluctus": 20000000, "Fonticulua Lapida": 3111000, "Fonticulua Segmentatus": 19010800,
    "Fonticulua Upupam": 5727600, "Frutexa Acus": 7774700, "Frutexa Collum": 1639800, "Frutexa Fera": 1632500,
    "Frutexa Flabellum": 1808900, "Frutexa Flammasis": 10326000, "Frutexa Metallicum": 1632500,
    "Frutexa Sponsae": 5988000, "Fumerola Aquatis": 6284600, "Fumerola Carbosis": 6284600,
    "Fumerola Extremus": 16202800, "Fumerola Nitris": 7500900, "Fungoida Bullarum": 3703200,
    "Fungoida Gelata": 3330300, "Fungoida Setisis": 1670100, "Fungoida Stabitis": 2680300, "Osseus Cornibus": 1483000,
    "Osseus Discus": 12934900, "Osseus Fractus": 4027800, "Osseus Pellebantus": 9739000, "Osseus Pumice": 3156300,
    "Osseus Spiralis": 2404700, "Recepta Conditivus": 14313700, "Recepta Deltahedronix": 16202800,
    "Recepta Umbrux": 12934900, "Stratum Araneamus": 2448900, "Stratum Cucumisis": 16202800,
    "Stratum Excutitus": 2448900, "Stratum Frigus": 2637500, "Stratum Laminamus": 2788300, "Stratum Limaxus": 1362000,
    "Stratum Paleas": 1362000, "Stratum Tectonicas": 19010800, "Tubus Cavas": 11873200, "Tubus Compagibus": 7774700,
    "Tubus Conducta": 7774700, "Tubus Rosarium": 2637500, "Tubus Sororibus": 5727600, "Tussock Albata": 3252500,
    "Tussock Capillum": 7025800, "Tussock Caputus": 3472400, "Tussock Catena": 1766600, "Tussock Cultro": 1766600,
    "Tussock Divisa": 1766600, "Tussock Ignis": 1849000, "Tussock Pennata": 5853800, "Tussock Pennatis": 1000000,
    "Tussock Propagito": 1000000, "Tussock Serrati": 4447100, "Tussock Stigmasis": 19010800,
    "Tussock Triticum": 7774700, "Tussock Ventusa": 3277700, "Tussock Virgam": 14313700}
_BV_LAST = {}
for _k, _v in BIO_VALUES.items():
    _BV_LAST.setdefault(_k.split()[-1].lower(), _v)
bio_learned = {}     # valores reales aprendidos de tus ventas (SellOrganicData)

def bio_value(name):
    """(valor, exacto?) de una especie."""
    if not name:
        return None, False
    if name.lower() in bio_learned:
        return bio_learned[name.lower()], True
    v = BIO_VALUES.get(name) or _BV_LAST.get(name.split()[-1].lower())
    return v, False

bio = {"species": None, "genus": None, "variant": None, "range": 100, "step": 0, "pts": [],
       "signals": {}, "genuses": {}, "done": {}, "unsold": 0, "unsold_cr": 0, "body": None, "ship": None, "footfall": {}, "hechas": []}
cur_st = {}          # ultimo Status.json leido (posicion en el planeta)

def bio_reset_sample():
    bio.update(species=None, genus=None, variant=None, step=0, pts=[])

def handle_bio(e):
    ev = e.get("event")
    if ev in ("ApproachBody", "Touchdown", "Liftoff", "Location") and e.get("Body"):
        if e.get("BodyType", "Planet") == "Planet" or ev != "Location":
            bio["body"] = e["Body"]
    if ev == "Touchdown" and e.get("Latitude") is not None:
        bio["ship"] = [e["Latitude"], e["Longitude"]]        # tambien cuando la nave aterriza sola (llamada)
    elif LIVE[0] and cur_st.get("Latitude") is not None and (
            (ev == "Disembark" and not e.get("SRV") and not e.get("Taxi") and e.get("OnPlanet")) or ev == "DockSRV"):
        bio["ship"] = [cur_st["Latitude"], cur_st["Longitude"]]   # estas junto a la nave
    elif ev == "Liftoff" and not e.get("PlayerControlled", True):
        bio["ship"] = None                                     # nave despedida: se va
    elif ev == "Liftoff":
        bio["ship"] = None
    if ev in ("LeaveBody", "FSDJump", "CarrierJump"):
        bio["body"] = bio["ship"] = None; bio_reset_sample(); bio["hechas"] = []   # v1.0b25
    elif ev == "ScanOrganic":
        key = (e.get("Genus") or "").replace("$Codex_Ent_", "").replace("_Genus_Name;", "")
        sp = e.get("Species_Localised") or e.get("Species")
        if e.get("ScanType") == "Log" or sp != bio["species"]:
            bio.update(species=sp, step=0, pts=[])
        bio.update(genus=e.get("Genus_Localised") or key, variant=e.get("Variant_Localised"),
                   range=BIO_RANGE.get(key, 100))
        if e.get("ScanType") == "Analyse":
            p3 = list(bio["pts"][-2:])                          # v1.0b25: 3.ª muestra y especie terminada
            if LIVE[0] and cur_st.get("Latitude") is not None:
                p3.append([cur_st["Latitude"], cur_st["Longitude"]])
            if p3:
                bio["hechas"] = (bio["hechas"] + [{"sp": sp, "pts": [[round(a_, 6), round(b_, 6)] for a_, b_ in p3]}])[-12:]
            bio.update(step=3, pts=[]); bio["unsold"] += 1
            v, _ = bio_value(sp)
            if v:
                bio["unsold_cr"] += v * (5 if bio["footfall"].get(bio["body"]) is False else 1)
            bio["done"].setdefault(bio["body"], set()).add(bio["genus"])
        else:
            bio["step"] = min(2, bio["step"] + 1)
            if LIVE[0] and cur_st.get("Latitude") is not None:
                bio["pts"].append([cur_st["Latitude"], cur_st["Longitude"]])
    elif ev in ("FSSBodySignals", "SAASignalsFound"):
        name = e.get("BodyName")
        for sg in e.get("Signals") or []:
            if "Biological" in (sg.get("Type") or ""):
                bio["signals"][name] = sg.get("Count")
        if e.get("Genuses"):
            bio["genuses"][name] = [g.get("Genus_Localised") or g.get("Genus") for g in e["Genuses"]]
    elif ev == "Scan" and "WasFootfalled" in e:
        bio["footfall"][e.get("BodyName")] = e["WasFootfalled"]
    elif ev in ("SellOrganicData", "Died"):
        bio["unsold"] = bio["unsold_cr"] = 0
        if ev == "Died":
            bio["hechas"] = []                                  # v1.0b25
        for s_ in e.get("BioData") or []:
            nm = s_.get("Species_Localised") or s_.get("Species")
            if nm and s_.get("Value"):
                bio_learned[nm.lower()] = s_["Value"]

# ---- estado en vivo (menu 11.2) ----
shipinfo = {"ship": None, "name": None, "ident": None, "hull": None}
suit = {"name": None, "loadout": None}

rhino_state = {}     # ShipID -> "A BORDO" / "FUERA" / "SIN RHINO"

def is_rhino(e):
    return "rhino" in ((e.get("SRVType") or "") + (e.get("Type") or "") + (info.get("srvtype") or "")).lower()

def rhino_label():
    if not shipinfo.get("rhino_bay"):
        return None
    return rhino_state.get(shipinfo.get("id"), "HANGAR")

def handle_live(e):
    ev = e.get("event")
    # estado del Rhino de la nave actual (antes de borrar srvtype)
    if ev in ("LaunchSRV", "DockSRV", "SRVDestroyed", "RestockVehicle", "BuyVehicle") and is_rhino(e):
        rhino_state[shipinfo.get("id")] = {"LaunchSRV": "FUERA", "SRVDestroyed": "SIN RHINO"}.get(ev, "A BORDO")
    if ev == "Loadout":
        items = [m.get("Item", "") for m in e.get("Modules") or []]
        shipinfo.update(ship=e.get("Ship_Localised") or (e.get("Ship") or "").replace("_", " ").title(),
                        name=e.get("ShipName"), ident=e.get("ShipIdent"), hull=e.get("HullHealth"),
                        id=e.get("ShipID"), rhino_bay=any("largebuggybay" in i for i in items))
    elif ev == "HullDamage" and e.get("PlayerPilot") and not e.get("Fighter"):
        shipinfo["hull"] = e.get("Health")
    elif ev == "RepairAll" or (ev == "Repair" and "hull" in str(e.get("Item", e.get("Items", ""))).lower()):
        shipinfo["hull"] = 1.0
    elif ev == "LaunchSRV":
        info["srvtype"] = e.get("SRVType_Localised") or e.get("SRVType")
    elif ev in ("DockSRV", "SRVDestroyed"):
        info["srvtype"] = info["srvcargo"] = info["srvinv"] = None
    elif ev == "Cargo" and e.get("Vessel") == "SRV":
        info["srvcargo"] = e.get("Count")
    elif ev == "SuitLoadout":
        suit.update(name=suit_name(e), loadout=e.get("LoadoutName"))

def live_pkt(st):
    return {"oxy": st.get("Oxygen"), "health": st.get("Health"), "temp": st.get("Temperature"),
            "weapon": st.get("SelectedWeapon_Localised") or st.get("SelectedWeapon"), "grav": st.get("Gravity"),
            "legal": st.get("LegalState"), "cargo": st.get("Cargo"), "alt": st.get("Altitude"),
            "ship": dict(shipinfo, rhino=rhino_label()), "suit": suit}

def bio_pkt(st):
    body = st.get("BodyName") or bio["body"]
    return {"body": body, "signals": bio["signals"].get(body), "genuses": bio["genuses"].get(body, []),
            "done": sorted(bio["done"].get(body, [])), "species": bio["species"], "genus": bio["genus"],
            "variant": bio["variant"], "step": bio["step"], "range": bio["range"], "pts": bio["pts"][-3:], "hechas": bio["hechas"],
            "unsold": bio["unsold"], "lat": st.get("Latitude"), "lon": st.get("Longitude"), "R": st.get("PlanetRadius"),
            "ship": bio["ship"], "hdg": st.get("Heading"),
            "value": bio_value(bio["species"])[0], "exact": bio_value(bio["species"])[1],
            "bonus": bio["footfall"].get(body) is False, "unsold_cr": bio["unsold_cr"]}

def orbit_of(e):
    o = {"id": e.get("BodyID"), "t": iso2epoch(e.get("timestamp"))}
    for k, src, nd in (("a", "SemiMajorAxis", 0), ("e", "Eccentricity", 4), ("i", "OrbitalInclination", 2),
                       ("w", "Periapsis", 2), ("W", "AscendingNode", 2), ("P", "OrbitalPeriod", 0), ("M", "MeanAnomaly", 2)):
        if src in e:
            o[k] = round(e[src], nd) if nd else round(e[src])
    return o

def orbits_pkt():
    out = []
    for b in explo["bodies"].values():
        e = b["raw"]
        o = orbit_of(e)
        o.update(name=b["name"], cls=b["cls"], dist=round(b["dist"]), first=b["first"], mapped=b["mapped"],
                 value=round(b["value"]), r=round(e.get("Radius", 0) / 1000),
                 star=e.get("StarType"), pc=e.get("PlanetClass"), rings=bool(e.get("Rings")),
                 par=[[k, v] for p in e.get("Parents") or [] for k, v in p.items()])
        out.append(o)
    for e in explo["bary"].values():
        out.append(orbit_of(e))
    if edsm["system"] == explo["system"]:
        own = {o["id"] for o in out}
        out += [o for o in edsm["orbits"] if o["id"] not in own]
    return out

def explo_pkt():
    bodies = list(explo["bodies"].values())
    ed = [o for o in edsm["orbits"] if o.get("name")] if edsm["system"] == explo["system"] else []
    own = {b["name"] for b in bodies}
    extra = [dict(o, src="edsm") for o in ed if o["name"] not in own]
    allb = bodies + extra
    # primero los destacables, luego el resto por valor (el panel lo pagina de 7 en 7)
    top = sorted(allb, key=lambda b: (not interesting(b), -b["value"]))[:42]
    return {"system": explo["system"], "total": explo["total"], "fss": explo["fss"], "scanned": len(bodies),
            "mapped": sum(b["mapped"] for b in bodies),
            "top": [[b["name"], b["cls"], round(b["dist"]), b["first"], b["mapped"], round(b["value"]), b.get("src")]
                    for b in top],
            "edsm_n": len(ed), "edsm_st": edsm["status"] if edsm["system"] == explo["system"] else "",
            "unsold": round(sum(unsold.values())), "unsold_n": len(unsold)}

# datos pesados que casi no cambian: solo se envian si cambian (y todos cada 5 s por si se pierde alguno)
HEAVY = ("outfit", "mktall", "rutaext", "matsall", "colonia", "colsys", "colbuy", "orbits", "explo", "sysinfo", "market", "rings", "mats", "carrier", "pack", "srvmats", "alien",
         "exdiary", "ranks", "routeinfo", "ppme", "dest", "mycg", "friends", "binds", "inara", "naves", "viajes", "sysbio", "asviaje")
_heavy, _full, last_size = {}, [0.0], [0]

# ---- v1.0b27: se apunta si el envío ha salido; un fallo de red ya no se calla ni cierra el sender ----
ENVIO = {"ok": 0.0, "red": None}                             # hora del último envío que salió / error de red si lo hay

def manda(data):
    try:
        sock.sendto(data, (PI_IP, PORT))
    except OSError as e:
        ENVIO["red"] = e
        return False
    ENVIO["ok"], ENVIO["red"] = time.time(), None
    return True

def send(obj):
    if not PI_IP:
        return                                               # v1.0b18: aún no se ha encontrado el panel
    out = obj
    if "Flags" in obj:
        now = time.time()
        full = now - _full[0] > 5
        if full:
            _full[0] = now
        out = dict(obj)
        for k in HEAVY:
            if k in out:
                js = json.dumps(out[k], sort_keys=True)
                if not full and _heavy.get(k) == js:
                    del out[k]
                else:
                    _heavy[k] = js
    data = b"Z" + zlib.compress(json.dumps(out).encode(), 6)
    if "Flags" in obj:
        last_size[0] = len(data)
    if len(data) < 60000:
        manda(data)
    elif "Flags" in obj:
        send_split(out)

def iso2epoch(s):
    try:
        return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))
    except (TypeError, ValueError):
        return None

def load_route():
    global route
    try:
        with open(os.path.join(DIR, "NavRoute.json"), encoding="utf-8") as f:
            r = json.load(f).get("Route") or []
        route = [(x.get("StarSystem", "?"), x.get("StarClass", "")) for x in r]
    except (OSError, ValueError):
        pass

def load_cargo():
    global cargo, cargo_mtime
    p = os.path.join(DIR, "Cargo.json")
    try:
        m = os.path.getmtime(p)
        if m == cargo_mtime:
            return
        with open(p, encoding="utf-8") as f:
            c = json.load(f)
        if c.get("Vessel", "Ship") == "SRV":            # bodega del Rhino / SRV
            info["srvcargo"] = c.get("Count", 0)
            info["srvinv"] = [[x.get("Name_Localised") or x.get("Name", "?").capitalize(), x.get("Count", 0)]
                              for x in c.get("Inventory") or []]
            cargo_mtime = m
            return
        if c.get("Vessel", "Ship") != "Ship":
            return
        cargo = [(x.get("Name_Localised") or x.get("Name", "?").capitalize(), x.get("Count", 0))
                 for x in c.get("Inventory") or []]
        cargok.clear()
        for x in c.get("Inventory") or []:
            k_ = (x.get("Name") or "").lower()
            if k_:
                cargok[k_] = cargok.get(k_, 0) + x.get("Count", 0)
        mining["limpets"] = sum(x.get("Count", 0) for x in c.get("Inventory") or [] if x.get("Name") == "drones")
        cargo_mtime = m
    except (OSError, ValueError):
        pass

def handle(e):
    global target
    ev = e.get("event")
    nav = info["nav"]
    if ev in ("Location", "FSDJump", "CarrierJump") and "StarSystem" in e:
        info["system"] = e["StarSystem"]
        info["starpos"] = e.get("StarPos")
        info["sysaddr"] = e.get("SystemAddress")
        target = None
        if ev == "FSDJump":
            nav["last"] = e.get("JumpDist")
            nav["target"] = nav["star"] = None
    elif ev == "LoadGame":
        gm = e.get("GameMode")
        info["mode"] = {"Open": "ABIERTO", "Solo": "SÓLO", "Group": "PRIVADO"}.get(gm, gm.upper() if gm else None)
    elif ev == "Loadout":
        info["fuelcap"] = (e.get("FuelCapacity") or {}).get("Main")
        info["cargocap"] = e.get("CargoCapacity")
    elif ev == "FSDTarget":
        nav["target"], nav["star"] = e.get("Name"), e.get("StarClass")
        nav["jumps"] = e.get("RemainingJumpsInRoute")
    elif ev == "NavRoute":
        load_route()
    elif ev == "NavRouteClear":
        route.clear(); nav["jumps"] = 0
    elif ev == "MissionAccepted":
        missions[e["MissionID"]] = [e.get("LocalisedName") or e.get("Name", "?"),
                                    e.get("DestinationSystem", ""), iso2epoch(e.get("Expiry"))]
    elif ev == "MissionRedirected" and e.get("MissionID") in missions:
        missions[e["MissionID"]][1] = e.get("NewDestinationSystem", "")
    elif ev in ("MissionCompleted", "MissionAbandoned", "MissionFailed"):
        missions.pop(e.get("MissionID"), None)
    elif ev == "ShipTargeted":
        if not e.get("TargetLocked"):
            target = None
        else:
            pilot = e.get("PilotName_Localised") or ""
            target = {"stype": (e.get("Ship") or "").lower(), "ship": e.get("Ship_Localised") or (e.get("Ship") or "").capitalize(),
                      "scan": e.get("ScanStage", 0), "pilot": pilot,
                      "cmdr": (e.get("PilotName") or "").startswith("$cmdr"),
                      "rank": e.get("PilotRank"), "shield": e.get("ShieldHealth"), "hull": e.get("HullHealth"),
                      "legal": e.get("LegalStatus"), "bounty": e.get("Bounty"),
                      "subsys": e.get("Subsystem_Localised"), "subhealth": e.get("SubsystemHealth"), "t": time.time(),
                      "subraw": (e.get("Subsystem") or "").lower(),
                      "faction": e.get("Faction_Localised") or e.get("Faction"), "power": e.get("Power_Localised") or e.get("Power")}
    elif ev in ("FSDJump", "SupercruiseEntry", "Docked", "Died"):
        target = None
    elif ev in ("LaunchFighter", "CrewLaunchFighter"):
        fighter["state"] = "out"
        fighter["pilot"] = "Tu" if e.get("PlayerControlled") else (e.get("Crew") or "Tripulante")
    elif ev == "DockFighter":
        fighter["state"] = "hangar"
    elif ev == "FighterDestroyed":
        fighter["state"] = "dead"
    elif ev == "FighterRebuilt":
        fighter["state"] = "ready"
    elif ev == "Missions":
        now = time.time()
        active = {}
        for m in e.get("Active") or []:
            mid = m.get("MissionID")
            active[mid] = missions.get(mid) or [m.get("Name", "?"), "", now + m.get("Expires", 0)]
        missions.clear(); missions.update(active)

# ---- rangos, avisos al panel y EDSM ----
ranks = {"rank": {}, "progress": {}, "cmdr": None}
notes = []           # [seq, tipo, texto] - avisos para el panel (alertas y cambio de menu)
note_seq = [0]
LIVE = [False]       # False mientras se leen los journals antiguos al arrancar

def note(kind, text=""):
    if not LIVE[0]:
        return
    note_seq[0] += 1
    notes.append([note_seq[0], kind, text])
    del notes[:-8]

def handle_more(e):
    ev = e.get("event")
    if ev == "Rank":
        ranks["rank"] = {k: v for k, v in e.items() if k not in ("timestamp", "event")}
    elif ev == "Progress":
        ranks["progress"] = {k: v for k, v in e.items() if k not in ("timestamp", "event")}
    elif ev in ("Promotion",):
        ranks["rank"].update({k: v for k, v in e.items() if k not in ("timestamp", "event")})
    elif ev in ("LoadGame", "Commander"):
        ranks["cmdr"] = e.get("Commander") or e.get("Name") or ranks["cmdr"]
    # avisos
    if ev == "StartJump" and e.get("JumpType") == "Hyperspace":
        note("jump", f"{e.get('StarSystem', '')}|{e.get('StarClass', '')}")
    elif ev == "FSDJump":
        note("jumpend", e.get("StarSystem", ""))
        if LIVE[0]:
            threading.Thread(target=fetch_edsm, args=(e.get("StarSystem"),), daemon=True).start()
    elif ev == "Interdicted":
        note("interdicted", f"{e.get('Interdictor_Localised') or e.get('Interdictor') or ''}|{int(bool(e.get('IsPlayer')))}")
    elif ev == "UnderAttack" and e.get("Target", "You") == "You":
        note("underattack")
    elif ev == "ShieldState":
        note("shields_up" if e.get("ShieldsUp") else "shields_down")
    elif ev == "HullDamage" and e.get("PlayerPilot") and not e.get("Fighter") and e.get("Health", 1) < 0.25:
        note("hull", f"{e.get('Health', 0) * 100:.0f}")
    elif ev == "HeatWarning":
        note("heat")
    elif ev == "DockingGranted":
        note("docking", str(e.get("LandingPad", "")))
    elif ev == "LaunchDrone" and e.get("Type") == "Prospector":
        note("prospector")
    elif ev == "LaunchSRV":
        note("srv")
    elif ev == "Disembark":
        note("foot")
    elif ev in ("Embark", "DockSRV"):
        note("embark")
    elif ev == "LaunchFighter" and not e.get("PlayerControlled"):
        note("fighter")
    elif ev == "Location" and LIVE[0]:
        threading.Thread(target=fetch_edsm, args=(e.get("StarSystem"),), daemon=True).start()

# ---- avisos extra: combustible en ruta, neutrones, gravedad ----
fuel_used = []       # combustible gastado en los ultimos saltos
cur_star = [None]    # clase de la estrella del sistema actual

def scoopable(c):
    return bool(c) and c.split("_")[0] in ("K", "G", "B", "F", "O", "A", "M")

def body_gravity(name):
    b = explo["bodies"].get(name)
    if b and b["raw"].get("SurfaceGravity"):
        return b["raw"]["SurfaceGravity"] / 9.80665
    if edsm["system"] == explo["system"]:
        for o in edsm["orbits"]:
            if o.get("name") == name and o.get("g"):
                return o["g"]
    return None

alerted = {"bodies": set(), "wanted": {}, "missions": set()}

def handle_alerts2(e):
    """Hallazgos, Codice, buscados, misiones en destino, recompensas pendientes y fin de sesion."""
    ev = e.get("event")
    if ev == "Scan" and e.get("BodyName") and ("PlanetClass" in e or "StarType" in e):
        b = explo["bodies"].get(e["BodyName"])
        if LIVE[0] and b and interesting(b) and b["name"] not in alerted["bodies"]:
            alerted["bodies"].add(b["name"])
            sysname = explo.get("system") or ""
            short = b["name"][len(sysname):].strip() if b["name"].startswith(sysname) else b["name"]
            note("find", f"{b['name']}|{b['cls']}|{round(b['value'])}|{int(b['first'])}|{round(body_value(e, True))}")
    elif ev == "CodexEntry" and e.get("IsNewEntry"):
        note("codex", f"{e.get('Name_Localised') or e.get('Name', '?')}|{e.get('SubCategory_Localised') or e.get('Category_Localised') or ''}|{e.get('Region_Localised') or ''}")
    elif ev == "ShipTargeted" and e.get("ScanStage") == 3 and (e.get("LegalStatus") or "").lower() == "wanted":
        key = (e.get("PilotName_Localised"), e.get("Ship"))
        if time.time() - alerted["wanted"].get(key, 0) > 120:
            alerted["wanted"][key] = time.time()
            note("wanted", f"{e.get('Ship_Localised') or (e.get('Ship') or '').capitalize()}|{e.get('PilotName_Localised') or ''}|{e.get('Bounty') or 0}")
    elif ev == "Bounty" and sess:
        sess["pending"] = sess.get("pending", 0) + (e.get("TotalReward") or e.get("Reward") or 0)
        sess["pending_n"] = sess.get("pending_n", 0) + 1
    elif ev == "RedeemVoucher" and e.get("Type") == "bounty" and sess:
        sess["pending"], sess["pending_n"] = 0, 0
    elif ev in ("FSDJump", "Location") and e.get("StarSystem"):
        here = [m[0] for m in missions.values() if m[1] == e["StarSystem"] and (not m[2] or m[2] > time.time())]
        if here:
            note("missionhere", f"{len(here)}|{here[0][:40]}")
    elif ev == "Shutdown" and sess and not music.get("sent"):
        music["sent"] = True
        ea = sess.get("earn") or {}
        tot = sum(ea.values())
        note("sessend", "|".join(str(x) for x in sess_end_vals()))

# ---- a pie y en vehiculo: mochila, crimenes, taxi, asentamientos, materiales del terreno ----
pack = {"cons": [], "n_items": 0, "n_comp": 0, "n_data": 0}
pack_mtime = [0]
srvmats = {}         # materiales recogidos desde que sacaste el vehiculo
CONS_ORDER = ["healthpack", "energycell", "amm_grenade_frag", "amm_grenade_emp", "amm_grenade_shield", "bypass"]
CRIME_ES = {"assault": "agresión", "murder": "asesinato", "piracy": "piratería", "fireInNoFireZone": "disparar en zona prohibida",
            "collidedAtSpeedInNoFireZone": "choque en zona prohibida", "dockingMajorTresspass": "allanamiento de plataforma",
            "dockingMinorTresspass": "invadir plataforma", "illegalCargo": "carga ilegal", "recklessWeaponsDischarge": "disparo imprudente",
            "onFoot_trespass": "allanamiento", "onFoot_theft": "robo", "onFoot_murder": "asesinato", "onFoot_assault": "agresión",
            "onFoot_identityTheft": "suplantación", "onFoot_breakingAndEntering": "entrada forzada",
            "onFoot_damagingDefences": "dañar defensas", "onFoot_overchargedPort": "sobrecargar puerto",
            "onFoot_carryingIllegalGoods": "objetos ilegales", "onFoot_arcCutterUse": "uso de cortador",
            "onFoot_recklessWeaponsDischarge": "disparo imprudente", "onFoot_propertyTheft": "robo"}

def load_backpack():
    p = os.path.join(DIR, "Backpack.json")
    try:
        m = os.path.getmtime(p)
        if m == pack_mtime[0]:
            return
        with open(p, encoding="utf-8") as f:
            b = json.load(f)
        pack_mtime[0] = m
    except (OSError, ValueError):
        return
    old = {k: c for k, _, c in pack.get("raw", [])}
    cons = [(x.get("Name", "").lower(), x.get("Name_Localised") or x.get("Name", "?"), x.get("Count", 0)) for x in b.get("Consumables") or []]
    cons.sort(key=lambda c: CONS_ORDER.index(c[0]) if c[0] in CONS_ORDER else 99)
    pack.update(raw=cons, cons=[[n, c] for _, n, c in cons],
                n_items=sum(x.get("Count", 0) for x in b.get("Items") or []),
                n_comp=sum(x.get("Count", 0) for x in b.get("Components") or []),
                n_data=sum(x.get("Count", 0) for x in b.get("Data") or []))
    if cur_st.get("Flags2", 0) & 1:
        for k, n, c in cons:
            if k in ("healthpack", "energycell") and c <= 1 and old.get(k, 99) > c:
                note("lowcons", f"{n}|{c}")

def handle_foot(e):
    ev = e.get("event")
    if ev == "CommitCrime":
        ct = e.get("CrimeType", "")
        name = CRIME_ES.get(ct) or ct.replace("onFoot_", "").replace("_", " ")
        note("crime", f"{name}|{e.get('Fine') or 0}|{e.get('Bounty') or 0}|{e.get('Faction', '')}")
    elif ev in ("BookTaxi", "BookDropship"):
        note("taxi", f"{'LANZADERA APEX' if ev == 'BookTaxi' else 'TRANSPORTE MILITAR'}|{e.get('DestinationSystem', '')}|"
                     f"{e.get('DestinationLocation', '')}|{e.get('Cost', 0)}")
    elif ev == "ApproachSettlement":
        fac = (e.get("StationFaction") or {}).get("Name") or ""
        rep = next((f[3] for f in sysinfo.get("facs") or [] if f[0] == fac[:30]), None)
        econ = ", ".join((x.get("Name_Localised") or "") for x in e.get("StationEconomies") or [])[:40]
        note("settle", f"{e.get('Name_Localised') or e.get('Name', '?')}|{fac}|{e.get('StationGovernment_Localised') or ''}|"
                       f"{econ}|{'' if rep is None else round(rep)}")
    elif ev == "LaunchSRV":
        srvmats.clear()
    elif ev == "MaterialCollected" and info.get("srvtype"):
        k = (e.get("Name") or "").lower()
        n = e.get("Name_Localised") or k.capitalize()
        srvmats[k] = [n, srvmats.get(k, [n, 0])[1] + (e.get("Count") or 1)]

def srvmats_pkt():
    out = []
    for k, (n, c) in sorted(srvmats.items(), key=lambda kv: -kv[1][1]):
        mx = MAT_MAX.get(MAT_GRADE.get(k))
        out.append([n, c, bool(mx and (mats.get(k) or [0, 0])[1] >= mx)])
    return out[:8]

# ---- combate con nave ----
combat = {"kills": [], "bonds": {}, "sd": None}
cmdr_seen = {}
hull_warned = [False]

def handle_combat(e):
    ev = e.get("event")
    handle_foot2(e)
    if ev == "LoadGame":
        combat.update(kills=[], bonds={}, sd=None, n=0)
    elif ev == "ShieldState":
        combat["sd"] = None if e.get("ShieldsUp") or not LIVE[0] else time.time()
    elif ev in ("VehicleSwitch", "FighterDestroyed", "LaunchFighter", "DockFighter"):
        combat["sd"] = None                               # los escudos del caza no son los de la nave
    elif ev in ("Bounty", "FactionKillBond", "PVPKill"):
        if ev == "Bounty":
            tgt, rew, kind = e.get("Target_Localised") or (e.get("Target") or "?").capitalize(), e.get("TotalReward") or e.get("Reward") or 0, "R"
        elif ev == "FactionKillBond":
            tgt, rew, kind = e.get("VictimFaction_Localised") or e.get("VictimFaction") or "?", e.get("Reward") or 0, "B"
            if "thargoid" in (e.get("VictimFaction") or "").lower():
                tgt, kind = "THARGOIDE", "T"
            fac = e.get("AwardingFaction_Localised") or e.get("AwardingFaction") or "?"
            combat["bonds"][fac] = combat["bonds"].get(fac, 0) + rew
        else:
            tgt, rew, kind = e.get("Victim") or "?", 0, "P"
        combat["kills"].insert(0, [tgt[:28], rew, kind, int(iso2epoch(e.get("timestamp")) or time.time())])
        del combat["kills"][8:]
        if LIVE[0]:
            veh = "F" if cur_st.get("Flags2", 0) & 1 else "S" if cur_st.get("Flags", 0) & (1 << 26) else "N"
        else:
            veh = "F" if footcz["onfoot"] else "N"
        combat["n"] = combat.get("n", 0) + 1
        ln, lc = ledger_tot()
        ctot = career_add(ev, veh)
        note("kill", f"{tgt[:28]}|{rew}|{kind}|{veh}|{footcz['n'] if veh == 'F' else combat['n']}|{ln}|{lc}|{ctot}")
    elif ev == "Interdicted" and e.get("Submitted"):
        note("submitted", f"{e.get('Interdictor_Localised') or e.get('Interdictor') or ''}|{int(bool(e.get('IsPlayer')))}")
    elif ev == "EscapeInterdiction":
        note("escaped", f"{e.get('Interdictor_Localised') or e.get('Interdictor') or ''}|{int(bool(e.get('IsPlayer')))}")
    elif ev == "HullDamage" and e.get("PlayerPilot") and not e.get("Fighter"):
        h = e.get("Health", 1)
        if h < 0.25 and not hull_warned[0]:
            hull_warned[0] = True
            note("rebuy", f"{h * 100:.0f}|{shipinfo.get('rebuy') or 0}")
        elif h > 0.5:
            hull_warned[0] = False
    elif ev in ("RepairAll", "Repair"):
        hull_warned[0] = False
    elif ev == "Died":
        k = (e.get("Killers") or [{}])[0] if e.get("Killers") else e
        note("died", f"{k.get('Name') or k.get('KillerName') or '?'}|{k.get('Ship') or k.get('KillerShip') or ''}|"
                     f"{k.get('Rank') or k.get('KillerRank') or ''}|{shipinfo.get('rebuy') or 0}")
        combat["sd"] = None
    elif ev == "ShipTargeted" and e.get("TargetLocked") and (e.get("PilotName") or "").startswith("$cmdr"):
        key = e.get("PilotName_Localised")
        if time.time() - cmdr_seen.get(key, 0) > 120:
            cmdr_seen[key] = time.time()
            note("cmdrtarget", f"{key or '?'}|{e.get('Ship_Localised') or (e.get('Ship') or '').capitalize()}|{e.get('PilotRank') or ''}")
    elif ev == "Loadout":
        shipinfo["rebuy"] = e.get("Rebuy")

# ---------- combate a pie: bajas, zona de conflicto y bonos sin cobrar (se guardan hasta cobrarlos) ----------
LEDGER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bonos_sin_cobrar.json")

def ledger_load():
    try:
        with open(LEDGER_FILE, encoding="utf-8") as f:
            L = json.load(f)
        L.setdefault("ts", ""); L.setdefault("bonds", {}); L.setdefault("bounties", {})
        return L
    except (OSError, ValueError):
        return {"ts": "", "bonds": {}, "bounties": {}}

ledger = ledger_load()

def ledger_save():
    try:
        with open(LEDGER_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(ledger, f, ensure_ascii=False)
        os.replace(LEDGER_FILE + ".tmp", LEDGER_FILE)
    except OSError:
        pass

def ledger_tot():
    n = sum(v[0] for k in ("bonds", "bounties") for v in ledger[k].values())
    c = sum(v[1] for k in ("bonds", "bounties") for v in ledger[k].values())
    return n, c

footcz = {"onfoot": False, "zone": "", "state": "", "side": "", "enemy": "", "n": 0, "t0": None, "t1": None,
          "suit": "", "weapons": [], "appr": None}
SUITS = {"tacticalsuit": "Dominator", "utilitysuit": "Maverick", "explorationsuit": "Artemis", "flightsuit": "Traje de vuelo"}

_seen_ts = {}

def ledger_new(ts):
    """Cada evento cuenta una sola vez aunque se relea el journal (tambien si hay varios en el mismo segundo)."""
    c = _seen_ts[ts] = _seen_ts.get(ts, 0) + 1
    if ts > ledger.get("ts", "") or (ts == ledger.get("ts") and c > ledger.get("k", 0)):
        ledger["ts"], ledger["k"] = ts, c
        return True
    return False

def is_foot():
    """A pie: en directo lo dice Status.json; al releer el journal, los eventos de bajar/subir."""
    if LIVE[0] and cur_st:
        return bool(cur_st.get("Flags2", 0) & 1)
    return footcz["onfoot"]

def suit_name(e):
    loc = e.get("SuitName_Localised") or ""
    if loc and not loc.startswith("$"):
        return loc
    base, _, cl = (e.get("SuitName") or "").lower().partition("_class")
    return SUITS.get(base, base.capitalize()) + (f" G{cl}" if cl.isdigit() else "")

def handle_foot2(e):
    ev, ts = e.get("event"), e.get("timestamp", "")
    new = ev in ("FactionKillBond", "Bounty", "RedeemVoucher", "Resurrect") and ledger_new(ts)
    if ev in ("FactionKillBond", "Bounty") and new:
        if ev == "FactionKillBond":
            key, facs = "bonds", [(e.get("AwardingFaction") or "?", e.get("Reward") or 0)]
        else:
            key = "bounties"
            facs = [(x.get("Faction") or "?", x.get("Reward") or 0) for x in (e.get("Rewards") or [])] \
                or [(e.get("VictimFaction") or "?", e.get("TotalReward") or 0)]
        for k, (f, v) in enumerate(facs):
            a = ledger[key].setdefault(f[:40], [0, 0])
            a[0] += 1 if k == 0 else 0
            a[1] += v
            if len(a) < 3:
                a.append(0)
            a[2] = iso2epoch(ts) or time.time()
        ledger_save()
    elif ev == "RedeemVoucher" and new:
        typ = (e.get("Type") or "").lower()
        key = "bonds" if typ == "combatbond" else "bounties" if typ == "bounty" else None
        if key:
            facs = [x.get("Faction") for x in (e.get("Factions") or []) if x.get("Faction")]
            if e.get("Faction"):
                facs.append(e["Faction"])
            sel = [k for k in ledger[key] if not facs or any(_fmatch(k, f) for f in facs)]
            note("redeem", f"{e.get('Amount') or 0}|{sum(ledger[key][k][1] for k in sel)}|{key}")
            if facs:
                for f in facs:
                    for k in [k for k in ledger[key] if _fmatch(k, f)]:
                        ledger[key].pop(k, None)
                tnow = iso2epoch(ts) or time.time()
                for k in [k for k, a in ledger[key].items() if len(a) > 2 and a[2] and tnow - a[2] > 30 * 86400]:
                    ledger[key].pop(k, None)             # mas de 30 dias: se dan por perdidas o cobradas
            else:
                ledger[key].clear()
        ledger_save()
    elif ev == "Resurrect" and new and (e.get("Option") or "").lower() == "rebuy":
        # solo se pierden al reaparecer pagando el seguro de la nave; a pie ("rejoin") se conservan
        ledger["bonds"].clear(); ledger["bounties"].clear(); ledger_save()
    if ev in ("CollectItems", "UseConsumable") and (e.get("Type") or "") == "Consumable":
        n = (e.get("Name") or "").lower()
        loc = e.get("Name_Localised") or n
        have = {k: c for k, _, c in pack.get("raw", [])}.get(n, 0)
        if ev == "CollectItems":
            footcz["lastpick"] = (n, ts)
            note("pickup", f"{n}|{loc}|{have + (e.get('Count') or 1)}")
        else:
            left = have if footcz.get("lastpick") == (n, ts) else max(0, have - 1)
            note("usecons", f"{n}|{loc}|{left}")
    if ev == "RedeemVoucher" and (e.get("Type") or "").lower() in ("combatbond", "bounty"):
        footcz.update(n=0, t0=None, t1=None)          # al cobrar el contador de bajas vuelve a cero
        combat["n"] = 0
    if ev in ("Disembark", "DropshipDeploy"):
        footcz["onfoot"] = True
    elif ev == "Embark":
        footcz["onfoot"] = False
    elif ev == "LoadGame":                          # si cargas la partida a pie, "Ship" es el traje
        footcz["onfoot"] = "suit" in (e.get("Ship") or "").lower()
    if ev == "BookDropship":
        footcz["zone"] = e.get("DestinationLocation") or ""
        note("dropship", f"{footcz['zone']}|{e.get('DestinationSystem') or ''}")
    elif ev == "ApproachSettlement":
        sf = e.get("StationFaction") or {}
        footcz["appr"] = (e.get("Name_Localised") or e.get("Name") or "", sf.get("Name") or "", sf.get("FactionState") or "")
        if e.get("Latitude") is not None:
            footcz["spos"] = [e["Latitude"], e["Longitude"], e.get("BodyName") or "", footcz["appr"][0]]
    elif ev == "DropshipDeploy":
        a = footcz.get("appr") or (footcz["zone"], "", "")
        footcz.update(zone=a[0] or footcz["zone"], state=a[2])
        note("deploy", f"{footcz['zone']}|{a[1]}|{a[2]}")
    elif ev == "SuitLoadout":
        sn = (e.get("SuitName") or "").lower()
        base, _, cl = sn.partition("_class")
        footcz["suit"] = SUITS.get(base, base.capitalize()) + (f" G{cl}" if cl.isdigit() else "")
        footcz["weapons"] = [m.get("ModuleName_Localised") or m.get("ModuleName") or "" for m in (e.get("Modules") or [])]
    elif ev == "FactionKillBond" and is_foot():
        t = iso2epoch(ts) or time.time()
        a = footcz.get("appr")
        if a and a[0] and a[0] != footcz["zone"]:          # otro asentamiento (el contador sigue hasta que cobres)
            footcz.update(zone=a[0], state=a[2])
        footcz["n"] += 1
        footcz["t0"] = footcz["t0"] or t
        footcz["t1"] = t
        footcz["side"] = e.get("AwardingFaction_Localised") or e.get("AwardingFaction") or ""
        footcz["enemy"] = e.get("VictimFaction_Localised") or e.get("VictimFaction") or ""

def footcz_pkt():
    if LIVE[0] and cur_st:
        footcz["onfoot"] = bool(cur_st.get("Flags2", 0) & 1)
    n, c = ledger_tot()
    mins = ((footcz["t1"] or 0) - (footcz["t0"] or 0)) / 60
    return {"onfoot": footcz["onfoot"], "zone": footcz["zone"], "state": footcz["state"], "side": footcz["side"],
            "enemy": footcz["enemy"], "n": footcz["n"], "rate": round(footcz["n"] / mins, 1) if mins >= 1 else None,
            "suit": footcz["suit"], "weapons": footcz["weapons"], "spos": footcz.get("spos"),
            "led": {"n": n, "cr": c,
                    "bonds": [sum(v[0] for v in ledger["bonds"].values()), sum(v[1] for v in ledger["bonds"].values())],
                    "bounties": [sum(v[0] for v in ledger["bounties"].values()), sum(v[1] for v in ledger["bounties"].values())]}}

# ---------- v0.71: llegada al salir de supercrucero, senales, lanzamientos, copiloto y modo OPERATIONS ----------
ops = {"on": False, "t0": None, "ship": "", "kills": 0, "cr": 0, "merits": 0, "mission": "", "target": "",
       "merc": None, "merc0": None, "lastgain": None, "pending": None}
crew = {"name": "", "paid": 0, "n": 0}
drop = {"name": "", "threat": 0, "t": 0}
GRENADES = ("amm_grenade_frag", "amm_grenade_emp", "amm_grenade_shield")


# ---------- v0.80: musica del juego y escuadron ----------
music = {"track": None, "sent": False, "tg": 0.0, "died": 0.0}
MENU_EXIT_EVENTS = ("Resurrect", "Location", "Docked", "Undocked", "Embark", "Disembark", "Touchdown", "Liftoff",
                    "SupercruiseEntry", "SupercruiseExit", "FSDJump", "ApproachBody")
COMBAT_MUSIC = ("Combat_Dogfight", "Combat_LargeDogFight", "Combat_Unknown", "Combat_SRV")
TG_MUSIC = ("Unknown_Encounter", "Unknown_Exploration", "Unknown_Settlement")

def sess_summary():
    ea = sess.get("earn") or {}
    tot = sum(ea.values())
    note("sessend", "|".join(str(x) for x in sess_end_vals()))

def handle_v080(e):
    ev = e.get("event")
    ts = iso2epoch(e.get("timestamp")) or time.time()
    if ev == "Died":
        music["died"] = ts
    if ev in MENU_EXIT_EVENTS and info.get("menu"):
        info["menu"] = False                      # de vuelta en la partida (p. ej. tras morir y reaparecer)
    if ev == "Music":
        tr, old = e.get("MusicTrack") or "", music["track"]
        music["track"] = tr
        if tr not in ("MainMenu", "NoTrack", "") and info.get("menu"):
            info["menu"] = False
        if tr == "MainMenu" and ts - music["died"] < 120:
            pass                                  # pantalla de carga tras morir: no es el menu principal
        elif tr == "MainMenu" and old != "MainMenu":
            music["pending"] = time.time()             # se confirma en menu_check() con el Status.json
        elif tr in COMBAT_MUSIC and old not in COMBAT_MUSIC:
            note("combatmusic", tr)
        elif tr in TG_MUSIC and time.time() - music["tg"] > 120:
            music["tg"] = time.time()
            note("thargmusic", tr)
        elif tr == "GalacticPowers" and old != tr:
            note("ppmenu", "")
        elif tr == "Squadrons" and old != tr:
            note("sqmenu", "")
    elif ev == "LoadGame":
        info["menu"] = False
        music["sent"] = False
        note("loadgame", "")
    elif ev == "SquadronStartup":
        squad["name"] = e.get("SquadronName") or ""
        squad["rank"] = e.get("CurrentRank")
    elif ev in ("SquadronPromotion", "SquadronDemotion"):
        squad["rank"] = e.get("NewRank")
    elif ev in ("LeftSquadron", "KickedFromSquadron", "DisbandedSquadron"):
        squad.update(name="", rank=None)

def handle_v071(e):
    ev = e.get("event")
    if ev == "SupercruiseDestinationDrop":
        drop.update(name=e.get("Type_Localised") or e.get("Type") or "", threat=e.get("Threat") or 0, t=time.time(),
                    market=bool(e.get("MarketID")))
        exd["signals"] = exd.get("signals", 0) + (0 if e.get("MarketID") else 1)
        if ops["on"]:
            ops["target"] = drop["name"]
    elif ev == "SupercruiseExit":
        recent = time.time() - drop["t"] < 30 if LIVE[0] else False
        nm = drop["name"] if recent else ""
        note("arrive", f"{nm}|{drop['threat'] if recent else 0}|{e.get('Body') or ''}|{e.get('BodyType') or ''}|"
                       f"{int(bool(recent and drop.get('market')))}")
        drop["t"] = 0
    elif ev in ("Embark", "Disembark"):
        drop["emb"] = iso2epoch(e.get("timestamp")) or time.time()
    elif ev == "BackpackChange":
        have = {k: c for k, _, c in pack.get("raw", [])}
        if abs((iso2epoch(e.get("timestamp")) or time.time()) - drop.get("emb", 0)) <= 2:
            return                                        # cambio de mochila al embarcar / desembarcar
        for x in e.get("Removed") or []:
            n = (x.get("Name") or "").lower()
            if n in GRENADES:
                note("thrown", f"{n}|{x.get('Name_Localised') or n}|{max(0, have.get(n, 0) - (x.get('Count') or 1))}")
    elif ev == "NpcCrewPaidWage":
        crew["paid"] += e.get("Amount") or 0
        crew["n"] += 1
        crew["name"] = e.get("NpcCrewName") or crew["name"]
    elif ev == "Statistics":
        mc = (e.get("Bank_Account") or {}).get("MercCoins_Current")
        if mc is not None:
            day_ = time.strftime("%Y-%m-%d", time.localtime(iso2epoch(e.get("timestamp")) or time.time()))
            if ops.get("mday") != day_:
                ops["mday"], ops["mbase"] = day_, mc
            elif ops["merc"] is not None and mc < ops["merc"]:
                ops["mbase"] -= ops["merc"] - mc            # gastadas: no cuentan como perdida
            g_ = mc - ops["mbase"]
            ops["lastgain"] = g_ if g_ > 0 else None
            ops["merc"] = mc
        if ops["pending"]:
            ops_summary()
    elif ev == "GameModeChange":
        gm = (e.get("GameMode") or "")
        if gm.lower().startswith("operation") and not ops["on"]:
            ops.update(on=True, t0=iso2epoch(e.get("timestamp")) or time.time(), kills=0, cr=0, merits=0,
                       target="", merc0=ops["merc"], pending=None)
            info["mode"] = "OPERACIÓN"
            note("opstart", f"{ops['ship']}|{squad.get('name', '')}")
        elif gm.lower() == "maingame" and ops["on"]:
            ops["on"] = False
            if info.get("mode") == "OPERACIÓN":
                info["mode"] = None
            ops["pending"] = time.time()               # el resumen sale al llegar las estadisticas (Merc Coin)
            ops["t1"] = iso2epoch(e.get("timestamp")) or time.time()
    elif ev == "LoadGame":
        ops["ship"] = e.get("Ship_Localised") or (e.get("Ship") or "").replace("_", " ")
    elif ev == "SquadronStartup":
        squad["name"] = e.get("SquadronName") or ""
    elif ev == "Missions" and ops["on"]:
        act = e.get("Active") or []
        ops["mission"] = act[0].get("Name", "") if act else ""
    elif ev == "Bounty" and ops["on"]:
        ops["kills"] += 1
        ops["cr"] += e.get("TotalReward") or sum(x.get("Reward", 0) for x in e.get("Rewards") or [])
    elif ev == "FactionKillBond" and ops["on"]:
        ops["kills"] += 1
        ops["cr"] += e.get("Reward") or 0
    elif ev == "PowerplayMerits" and ops["on"]:
        ops["merits"] += e.get("MeritsGained") or 0

squad = {"name": ""}

def ops_summary():
    if not ops["pending"]:
        return
    gain = (ops["merc"] - ops["merc0"]) if ops["merc"] is not None and ops["merc0"] is not None else ""
    mins = round(((ops.get("t1") or time.time()) - (ops["t0"] or time.time())) / 60)
    note("opend", f"{ops['kills']}|{ops['cr']}|{gain}|{ops['merits']}|{mins}")
    ops["pending"] = None

def check_ops():
    if ops["pending"] and time.time() - ops["pending"] > 30:     # si no llegan estadisticas
        ops_summary()

def ops_pkt():
    return {"on": ops["on"], "ship": ops["ship"], "kills": ops["kills"], "cr": ops["cr"], "merits": ops["merits"],
            "mission": ops["mission"], "target": ops["target"], "merc": ops["merc"], "lastgain": ops["lastgain"] if ops.get("mday") == time.strftime("%Y-%m-%d") else None,
            "t0": ops["t0"], "crew": crew}

def combat_pkt():
    return {"kills": combat["kills"], "sd": combat["sd"],
            "bonds": sorted([[f[:30], v] for f, v in combat["bonds"].items()], key=lambda x: -x[1])[:4]}

def check_missions():
    if not LIVE[0]:
        return
    now = time.time()
    for mid, (name, dest, exp) in list(missions.items()):
        if exp and 0 < exp - now < 3600 and mid not in alerted["missions"]:
            alerted["missions"].add(mid)
            note("missionexp", f"{name[:40]}|{int((exp - now) // 60)}|{dest or ''}")

def handle_alerts(e):
    ev = e.get("event")
    handle_alerts2(e)
    handle_foot(e)
    handle_combat(e)
    handle_explo_alerts(e)
    handle_exdiary(e)
    handle_alien(e)
    handle_friends(e)
    handle_cg(e)
    handle_v071(e)
    handle_v080(e)
    handle_v088(e)
    handle_v089(e)
    handle_v092(e)
    handle_v096(e)
    handle_v094(e)
    handle_v100b3(e)
    if ev == "LoadGame":
        edmc_check("juego")
    if ev == "SystemsShutdown":
        note("shutdown", "")
    if ev == "StartJump" and e.get("JumpType") == "Hyperspace":
        cur_star[0] = e.get("StarClass")
    elif ev == "Location":
        cur_star[0] = None
    elif ev == "FSDJump":
        if e.get("FuelUsed"):
            fuel_used.append(e["FuelUsed"]); del fuel_used[:-5]
        ahead = route_ahead()
        if not LIVE[0] or not ahead or not fuel_used:
            return
        avg = sum(fuel_used) / len(fuel_used)
        n = next((i + 1 for i, (_, c) in enumerate(ahead) if scoopable(c)), None)
        name = ahead[n - 1][0] if n else ""
        jumps = n or len(ahead)
        need, have = jumps * avg, e.get("FuelLevel", 0)
        if have < need * 1.1:                          # 10% de margen
            kind = "here" if scoopable(cur_star[0]) else "no"
            note("fuelroute", f"{kind}|{have:.1f}|{need:.1f}|{jumps}|{name}")
    elif ev == "Liftoff" and e.get("PlayerControlled") is False:
        note("shipgone")
    elif ev == "Touchdown" and e.get("PlayerControlled") is False:
        note("shipland", f"{e.get('Latitude', '')}|{e.get('Longitude', '')}")
    elif ev == "JetConeBoost":
        note("jetcone", f"{e.get('BoostValue', 4):g}")
    elif ev == "JetConeDamage":
        note("jetdmg", e.get("Module_Localised") or e.get("Module") or "")
    elif ev == "ApproachBody":
        g = body_gravity(e.get("Body"))
        if g and g >= 1.5:
            note("gravity", f"{g:.2f}|{e.get('Body', '')}")

# ---- anillos y puntos calientes de mineria (menu 7.4) ----
RING_CLS = {"eRingClass_Metalic": "METÁLICO", "eRingClass_MetalRich": "RICO EN METAL",
            "eRingClass_Rocky": "ROCOSO", "eRingClass_Icy": "HELADO"}
RESERVE = {"PristineResources": "PRÍSTINAS", "MajorResources": "MAYORES", "CommonResources": "COMUNES",
           "LowResources": "BAJAS", "DepletedResources": "AGOTADAS"}
rings = {}           # planeta -> {"reserve": .., "rings": {nombre: clase}}
hotspots = {}        # anillo -> [[mineral, cantidad]]

def handle_rings(e):
    ev = e.get("event")
    if ev == "Scan" and e.get("Rings") and e.get("BodyName"):
        rings[e["BodyName"]] = {"reserve": RESERVE.get(e.get("ReserveLevel"), ""),
                                "rings": {r.get("Name"): RING_CLS.get(r.get("RingClass"), "")
                                          for r in e["Rings"] if "Belt" not in (r.get("Name") or "")}}
    elif ev == "SAASignalsFound" and (e.get("BodyName") or "").endswith(" Ring"):
        hotspots[e["BodyName"]] = [[s.get("Type_Localised") or s.get("Type", "?"), s.get("Count", 0)]
                                   for s in e.get("Signals") or []]
    elif ev in ("SAASignalsFound", "FSSBodySignals") and e.get("BodyName"):
        # señales del planeta, incluidas las zonas de mineria de superficie (Rhino), sea cual sea su nombre
        sig = [[s.get("Type_Localised") or s.get("Type", "?"), s.get("Count", 0), s.get("Type", "")]
               for s in e.get("Signals") or []]
        if sig and (ev == "SAASignalsFound" or e["BodyName"] not in planet_sig):
            planet_sig[e["BodyName"]] = sig
    if ev and ev not in LOGGED_EV and any(k in ev for k in ("Mining", "Deposit", "Rhino")):
        LOGGED_EV.add(ev)
        pass                                         # (antes: aviso de prueba de eventos de mineria)

planet_sig = {}      # planeta -> [[señal, cantidad, tipo interno]]
LOGGED_EV = set()

def rings_pkt(st):
    body = st.get("BodyName") or ""
    planet = body.rsplit(" ", 2)[0] if body.endswith(" Ring") else body
    if not planet:
        return {}
    info_ = rings.get(planet) or {}
    names = dict(info_.get("rings") or {})
    for k in hotspots:
        if k.startswith(planet + " ") and k.endswith(" Ring"):
            names.setdefault(k, "")
    sig = [s[:2] for s in planet_sig.get(planet, [])]
    out = [[n[len(planet):].strip(), c, hotspots.get(n)] for n, c in sorted(names.items())]
    return {"planet": planet, "reserve": info_.get("reserve", ""), "rings": out, "signals": sig,
            "here": body if body != planet else ""}

# ---- politica del sistema y de la estacion (menu 3) ----
sysinfo = {}
STATE_ES = {"None": "", "Boom": "AUGE", "Bust": "QUIEBRA", "CivilUnrest": "DISTURBIOS", "CivilWar": "GUERRA CIVIL",
            "Election": "ELECCIONES", "Expansion": "EXPANSIÓN", "Famine": "HAMBRUNA", "Investment": "INVERSIÓN",
            "Lockdown": "BLOQUEO", "Outbreak": "BROTE", "Retreat": "RETIRADA", "War": "GUERRA",
            "CivilLiberty": "LIBERTAD CIVIL", "PirateAttack": "ATAQUE PIRATA", "Blight": "PLAGA",
            "Drought": "SEQUÍA", "InfrastructureFailure": "FALLO INFRAESTR.", "NaturalDisaster": "DESASTRE",
            "PublicHoliday": "FIESTA", "Terrorism": "TERRORISMO", "ColdWar": "GUERRA FRÍA"}
PP_ES = {"Stronghold": "BASTIÓN", "Fortified": "FORTIFICADO", "Exploited": "EXPLOTADO",
         "Unoccupied": "SIN OCUPAR", "Contested": "EN DISPUTA", "InPrepareRadius": "PREPARACIÓN",
         "Controlled": "CONTROLADO", "Prepared": "PREPARADO", "HomeSystem": "SEDE"}

ALLEG_ES = {"Federation": "Federación", "Empire": "Imperio", "Alliance": "Alianza", "Independent": "Independiente",
            "Thargoid": "Thargoide", "Guardian": "Guardianes", "PilotsFederation": "Pilots Federation"}

ppme = {}            # tu Powerplay: potencia, rango, meritos, meritos de la sesion

def handle_ppme(e):
    ev = e.get("event")
    if ev == "Powerplay":
        ppme.update(power=e.get("Power"), rank=e.get("Rank"), merits=e.get("Merits"))
    elif ev == "PowerplayMerits":
        ppme.update(power=e.get("Power", ppme.get("power")), merits=e.get("TotalMerits", ppme.get("merits")))
        ppme["session"] = ppme.get("session", 0) + (e.get("MeritsGained") or 0)
    elif ev == "PowerplayRank":
        ppme["rank"] = e.get("Rank", ppme.get("rank"))
    elif ev in ("PowerplayJoin", "PowerplayDefect"):
        ppme.update(power=e.get("Power") or e.get("ToPower"), rank=1, merits=0)
    elif ev == "PowerplayLeave":
        ppme.clear()
    elif ev == "LoadGame":
        ppme["session"] = 0

def handle_sysinfo(e):
    ev = e.get("event")
    handle_ppme(e)
    if ev in ("FSDJump", "Location", "CarrierJump") and e.get("StarSystem"):
        sf = e.get("SystemFaction") or {}
        facs = sorted(e.get("Factions") or [], key=lambda f: -f.get("Influence", 0))
        sysinfo.clear()
        sysinfo.update(
            faction=sf.get("Name"), fstate=STATE_ES.get(sf.get("FactionState"), sf.get("FactionState") or ""),
            gov=e.get("SystemGovernment_Localised") or "", alleg=ALLEG_ES.get(e.get("SystemAllegiance"), e.get("SystemAllegiance") or "Independiente"),
            sec=e.get("SystemSecurity_Localised") or "", econ=e.get("SystemEconomy_Localised") or "",
            pop=e.get("Population"),
            pp=e.get("ControllingPower"), ppstate=PP_ES.get(e.get("PowerplayState"), e.get("PowerplayState") or ""),
            powers=e.get("Powers") or [],
            pp_prog=e.get("PowerplayStateControlProgress"),
            pp_reinf=e.get("PowerplayStateReinforcement"), pp_under=e.get("PowerplayStateUndermining"),
            pp_conf=sorted([[c.get("Power", "?"), c.get("ConflictProgress", 0)] for c in e.get("PowerplayConflictProgress") or []],
                           key=lambda c: -c[1]),
            facs=[[f.get("Name", "?")[:30], round(f.get("Influence", 0) * 100, 1),
                   STATE_ES.get(f.get("FactionState"), f.get("FactionState") or ""), f.get("MyReputation")]
                  for f in facs[:6]])
    if ev in ("Docked", "Location") and e.get("StationName"):
        stf = e.get("StationFaction") or {}
        sysinfo.update(st_name=e.get("StationName"), st_faction=stf.get("Name"),
                       st_fstate=STATE_ES.get(stf.get("FactionState"), stf.get("FactionState") or ""),
                       st_gov=e.get("StationGovernment_Localised") or "", st_alleg=ALLEG_ES.get(e.get("StationAllegiance"), e.get("StationAllegiance") or ""))
        lp = e.get("LandingPads") or {}
        sysinfo["st_pads"] = [lp.get("Small", 0), lp.get("Medium", 0), lp.get("Large", 0)] if lp else None   # v1.0b21
    elif ev == "Undocked":
        for k in ("st_name", "st_faction", "st_fstate", "st_gov", "st_alleg", "st_pads"):
            sysinfo.pop(k, None)

# ---- destino dentro del sistema (menu 3) ----
settlements = {}     # nombre -> {"lat", "lon", "body"} (puertos y asentamientos planetarios)

def handle_settlements(e):
    ev = e.get("event")
    if ev == "ApproachSettlement" and e.get("Latitude") is not None:
        for k in {e.get("Name_Localised"), e.get("Name")} - {None}:
            settlements[k] = {"lat": e["Latitude"], "lon": e["Longitude"], "body": e.get("BodyName")}
    elif ev in ("FSDJump", "CarrierJump"):
        settlements.clear()

def dest_pkt(st):
    D = st.get("Destination") or {}
    if not D or (info.get("sysaddr") and D.get("System") != info.get("sysaddr")):
        return None
    name = D.get("Name_Localised") or D.get("Name") or ""
    bid = D.get("Body")
    out = {"name": name, "src": ""}
    b = explo["bodies"].get(name)
    if b:
        e = b["raw"]
        out.update(name=b["name"], cls=b["cls"], dist=round(b["dist"]), land=e.get("Landable"),
                   g=round(e["SurfaceGravity"] / 9.80665, 2) if e.get("SurfaceGravity") else None,
                   rings=bool(e.get("Rings")), tf=e.get("TerraformState") == "Terraformable",
                   first=b["first"], mapped=b["mapped"], value=round(b["value"]), src="escaneo")
    else:
        o = None
        if edsm["system"] == explo["system"]:
            o = next((x for x in edsm["orbits"] if x.get("name") == name), None)
        if o:
            out.update(cls=o.get("cls"), dist=o.get("dist"), land=o.get("land"), g=o.get("g"),
                       rings=o.get("rings"), tf=o.get("tf"), value=o.get("value"), src="EDSM")
    sig = planet_sig.get(out["name"])
    if sig:
        out["signals"] = [s[:2] for s in sig]
    stl = settlements.get(name) or settlements.get(D.get("Name"))
    if stl:
        out.update(lat=stl["lat"], lon=stl["lon"], sbody=stl["body"])
    return out

# ---- materiales de ingenieria (menu 12.5) ----
MAT_MAX = {1: 300, 2: 250, 3: 200, 4: 150, 5: 100}
_G = {
    1: "carbon iron lead nickel phosphorus rhenium sulphur salvagedalloys temperedalloys heatconductionwiring "
       "basicconductors mechanicalscrap gridresistors wornshieldemitters compactcomposites crystalshards "
       "chemicalstorageunits scrambledemissiondata disruptedwakeechoes shieldcyclerecordings encryptedfiles "
       "bulkscandata legacyfirmware",
    2: "arsenic chromium germanium manganese vanadium zinc zirconium galvanisingalloys heatresistantceramics "
       "heatdispersionplate conductivecomponents mechanicalequipment hybridcapacitors shieldemitters "
       "filamentcomposites uncutfocuscrystals chemicalprocessors archivedemissiondata fsdtelemetry "
       "shieldsoakanalysis encryptioncodes scanarchives consumerfirmware",
    3: "boron cadmium mercury molybdenum niobium tin tungsten phasealloys precipitatedalloys heatexchangers "
       "conductiveceramics mechanicalcomponents electrochemicalarrays shieldingsensors highdensitycomposites "
       "focuscrystals chemicaldistillery emissiondata wakesolutions shielddensityreports symmetrickeys "
       "scandatabanks industrialfirmware",
    4: "antimony polonium ruthenium selenium technetium tellurium yttrium protolightalloys thermicalloys heatvanes "
       "conductivepolymers configurablecomponents polymercapacitors compoundshielding fedproprietarycomposites "
       "refinedfocuscrystals chemicalmanipulators decodedemissiondata hyperspacetrajectories shieldpatternanalysis "
       "encryptionarchives encodedscandata securityfirmware",
    5: "protoradiolicalloys militarygradealloys protoheatradiators biotechconductors improvisedcomponents "
       "militarysupercapacitors imperialshielding fedcorecomposites exquisitefocuscrystals pharmaceuticalisolators "
       "compactemissionsdata dataminedwake shieldfrequencydata adaptiveencryptors classifiedscandata embeddedfirmware"}
MAT_GRADE = {n: g for g, names in _G.items() for n in names.split()}
mats = {}            # id -> [nombre, cantidad]

def mat_add(name, count, local=None):
    if not name:
        return
    k = name.lower()
    m = mats.setdefault(k, [local or name.capitalize(), 0])
    if local:
        m[0] = local
    old = m[1]
    mx = MAT_MAX.get(MAT_GRADE.get(k))
    m[1] = max(0, min(mx or 10 ** 6, old + count))
    if mx and count > 0 and old < mx <= m[1]:
        note("matfull", f"{m[0]}|{mx}")

def handle_mats(e):
    ev = e.get("event")
    if ev == "Materials":
        mats.clear()
        for cat in ("Raw", "Manufactured", "Encoded"):
            for x in e.get(cat) or []:
                mats[x["Name"].lower()] = [x.get("Name_Localised") or x["Name"].capitalize(), x.get("Count", 0)]
    elif ev == "MaterialCollected":
        mat_add(e.get("Name"), e.get("Count", 1), e.get("Name_Localised"))
    elif ev == "MaterialDiscarded":
        mat_add(e.get("Name"), -e.get("Count", 1))
    elif ev == "MaterialTrade":
        p, r = e.get("Paid") or {}, e.get("Received") or {}
        mat_add(p.get("Material"), -p.get("Quantity", 0), p.get("Material_Localised"))
        mat_add(r.get("Material"), r.get("Quantity", 0), r.get("Material_Localised"))
    elif ev == "EngineerCraft":
        for x in e.get("Ingredients") or []:
            mat_add(x.get("Name"), -x.get("Count", 0))
    elif ev in ("Synthesis", "TechnologyBroker"):
        for x in e.get("Materials") or []:
            mat_add(x.get("Name"), -x.get("Count", 0))
    elif ev == "MissionCompleted":
        for x in e.get("MaterialsReward") or []:
            mat_add(x.get("Name"), x.get("Count", 0), x.get("Name_Localised"))
    elif ev == "EngineerContribution" and e.get("Type") == "Materials":
        mat_add(e.get("Material"), -e.get("Quantity", 0))

def mats_pkt():
    rows = []
    for k, (n, c) in mats.items():
        mx = MAT_MAX.get(MAT_GRADE.get(k))
        if mx:
            rows.append([n[:28], c, mx])
    rows.sort(key=lambda r: (-r[1] / r[2], r[0]))
    return {"n": len(mats), "full": sum(r[1] >= r[2] for r in rows), "list": rows[:60]}

# ---- portanaves (menu 12.6) ----
carrier = {}
sqcarrier = {}             # portanaves de escuadron (solo su sistema y su numero)

def handle_carrier(e):
    ev = e.get("event")
    if ev == "CarrierStats":
        fin_, sp_ = e.get("Finance") or {}, e.get("SpaceUsage") or {}
        carrier.update(access=e.get("DockingAccess"), notorious=bool(e.get("AllowNotorious")),
                       avail=fin_.get("AvailableBalance"), reserve=fin_.get("ReserveBalance"),
                       jump=e.get("JumpRangeCurr"), free=sp_.get("FreeSpace"), cargo=sp_.get("Cargo"),
                       crew=[c.get("CrewRole") for c in (e.get("Crew") or []) if c.get("Activated") and c.get("Enabled", True)])
        carrier.update(id=e.get("CarrierID", carrier.get("id")), name=e.get("Name"), callsign=e.get("Callsign"), fuel=e.get("FuelLevel"),
                       balance=(e.get("Finance") or {}).get("CarrierBalance"))
    elif ev == "CarrierJumpRequest":
        carrier.update(dest=e.get("SystemName"), dest_body=e.get("Body"),
                       depart=iso2epoch(e.get("DepartureTime")) or (iso2epoch(e.get("timestamp")) or time.time()) + 15 * 60)
    elif ev == "CarrierJumpCancelled":
        carrier.update(dest=None, depart=None)
    elif ev == "CarrierLocation" and e.get("CarrierType") == "SquadronCarrier":
        sqcarrier.update(id=e.get("CarrierID"), system=e.get("StarSystem"))
    elif ev in ("CarrierJump", "CarrierLocation"):
        if ev == "CarrierJump" and sqcarrier.get("id") and e.get("MarketID") == sqcarrier["id"]:
            sqcarrier["system"] = e.get("StarSystem"); return
        carrier.update(system=e.get("StarSystem"), dest=None, depart=None)
        if ev == "CarrierLocation" and e.get("CarrierID"):
            carrier["id"] = e["CarrierID"]
    elif ev == "CarrierDepositFuel":
        carrier["fuel"] = e.get("Total", carrier.get("fuel"))
    elif ev in ("CarrierFinance", "CarrierBankTransfer"):
        carrier["balance"] = e.get("CarrierBalance", carrier.get("balance"))

def carrier_pkt():
    if carrier.get("dest") and carrier.get("depart") and time.time() > carrier["depart"] + 120:
        carrier.update(system=carrier["dest"], dest=None, depart=None)      # ya ha llegado
    return carrier

# ---- mercado (menu 12.7) ----
market = {}

def load_market():
    try:
        with open(os.path.join(DIR, "Market.json"), encoding="utf-8") as f:
            m = json.load(f)
        with open(os.path.join(DIR, "Cargo.json"), encoding="utf-8") as f:
            inv = {x.get("Name", "").lower(): x.get("Count", 0) for x in json.load(f).get("Inventory") or []
                   if not x.get("Stolen")}
    except (OSError, ValueError):
        return
    rows, best, colbuy = [], [], []
    for it in m.get("Items") or []:
        key = (it.get("Name") or "").lower().strip("$").replace("_name;", "")
        name = (it.get("Name_Localised") or key)[:26]
        sell, mean = it.get("SellPrice", 0), it.get("MeanPrice", 0)
        if key in inv and sell:
            rows.append([name, inv[key], sell, mean, it.get("Demand", 0)])
        if sell and mean and it.get("Demand", 0) > 0:
            best.append([name, sell, mean])
        if it.get("Stock", 0) > 0 and col_need().get(key):
            colbuy.append([name, it.get("Stock", 0), it.get("BuyPrice", 0), col_need()[key], key])
    rows.sort(key=lambda r: -r[1] * r[2])
    best.sort(key=lambda r: -(r[1] - r[2]) / r[2])
    if market.get("station") and market.get("station") != m.get("StationName"):
        market_prev.clear(); market_prev.update(market)
    market.clear()
    market.update(station=m.get("StationName"), mid=m.get("MarketID"), sys=m.get("StarSystem"),
                  t=iso2epoch(m.get("timestamp")) or time.time(), sell=rows[:20], best=best[:8],
                  col=sorted(colbuy, key=lambda r: -r[3])[:20])

def handle_market(e):
    if e.get("event") == "Market":
        load_market()
        note("market")

# EDSM: cuerpos de sistemas ya explorados por otros (para el menu 7.2)
edsm = {"system": None, "orbits": [], "status": ""}
EDSM_STAR = {"Neutron Star": "N", "Black Hole": "H", "Supermassive Black Hole": "SupermassiveBlackHole",
             "T Tauri Star": "TTS", "Herbig Ae/Be Star": "AeBe"}
EDSM_PLANET = {"Earth-like world": "Earthlike body", "Water world": "Water world", "Ammonia world": "Ammonia world",
               "High metal content world": "High metal content body", "Metal-rich body": "Metal rich body",
               "Icy body": "Icy body", "Rocky body": "Rocky body", "Rocky Ice world": "Rocky ice body",
               "Class I gas giant": "Sudarsky class I gas giant", "Class II gas giant": "Sudarsky class II gas giant"}

def edsm_epoch(s):
    try:
        return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
    except (TypeError, ValueError):
        return None

arrival = {"t": 0, "sys": None}
newsys_done = set()
STAR_ES = {"N": "NEUTRONES", "H": "AGUJERO NEGRO", "SupermassiveBlackHole": "AGUJERO NEGRO", "TTS": "T TAURI", "AeBe": "HERBIG AE/BE"}

def arrival_note(system, nbodies):
    """Ficha de llegada: solo justo despues de un salto (no al arrancar)."""
    if not LIVE[0] or arrival["sys"] != system or time.time() - arrival["t"] > 20:
        return
    arrival["sys"] = None
    c = cur_star[0] or ""
    cls = STAR_ES.get(c) or ("ENANA BLANCA" if c.startswith("D") else f"CLASE {c}" if c else "?")
    note("arrive", f"{system}|{cls}|{int(scoopable(c))}|{'' if nbodies is None else nbodies}")

def handle_explo_alerts(e):
    ev = e.get("event")
    if ev == "FSDJump" and LIVE[0]:
        arrival.update(t=time.time(), sys=e.get("StarSystem"))
    elif ev == "Scan" and "StarType" in e and e.get("DistanceFromArrivalLS", 1) == 0 and e.get("WasDiscovered") is False:
        sysn = explo.get("system")
        if sysn and sysn not in newsys_done:
            newsys_done.add(sysn)
            note("newsys", f"{sysn}|{e.get('StarType', '')}")

# ---- amigos y ala (menu 11, cara AMIGOS) ----
friends = {}         # nombre -> [estado, epoch]
wing = []

def handle_friends(e):
    ev = e.get("event")
    if ev == "Friends" and e.get("Name"):
        n, st = e["Name"], e.get("Status", "")
        prev = (friends.get(n) or [None])[0]
        friends[n] = [st, time.time()]
        if st == "Online" and prev != "Online":
            note("friend", f"{n}|on")
        elif st == "Offline" and prev == "Online":
            note("friend", f"{n}|off")
        elif st == "Requested":
            note("friend", f"{n}|req")
    elif ev == "WingInvite":
        note("wing", f"{e.get('Name', '?')}|invite")
    elif ev == "WingJoin":
        wing[:] = list(e.get("Others") or [])
        note("wing", f"{', '.join(wing) or '-'}|join")
    elif ev == "WingAdd" and e.get("Name"):
        if e["Name"] not in wing:
            wing.append(e["Name"])
        note("wing", f"{e['Name']}|add")
    elif ev == "WingLeave":
        wing.clear()
        note("wing", "-|leave")
    elif ev == "LoadGame":
        wing.clear(); friends.clear()

# ---------- objetivos comunitarios en los que participas (evento CommunityGoal) ----------
mycg = {}            # CGID -> datos

def handle_cg(e):
    if e.get("event") != "CommunityGoal":
        return
    seen = set()
    for g in e.get("CurrentGoals") or []:
        gid = g.get("CGID")
        seen.add(gid)
        tier = g.get("TierReached") or ""
        prev = (mycg.get(gid) or {}).get("tier")
        mycg[gid] = {"title": g.get("Title", "?"), "sys": g.get("SystemName", ""), "market": g.get("MarketName", ""),
                     "expiry": g.get("Expiry", ""), "complete": bool(g.get("IsComplete")),
                     "total": g.get("CurrentTotal"), "mine": g.get("PlayerContribution"),
                     "contrib": g.get("NumContributors"), "tier": tier,
                     "top": (g.get("TopTier") or {}).get("Name", ""), "band": g.get("PlayerPercentileBand"),
                     "toprank": bool(g.get("PlayerInTopRank"))}
        num = lambda t: "".join(c for c in (t or "") if c.isdigit())   # el juego alterna "Tier 5" / "Nivel 5"
        if prev and tier and num(tier) != num(prev) and not g.get("IsComplete"):
            note("cg", f"{mycg[gid]['title']}|{tier}")
    for gid in list(mycg):
        if gid not in seen:
            del mycg[gid]

def mycg_pkt():
    return list(mycg.values())

def friends_pkt():
    now = time.time()
    on = sorted(n for n, (s, t) in friends.items() if s == "Online")
    off = sorted(((n, int((now - t) // 60)) for n, (s, t) in friends.items() if s == "Offline" and now - t < 6 * 3600),
                 key=lambda x: x[1])[:6]
    return {"on": on, "off": [list(x) for x in off], "wing": wing}

# ---- thargoides y guardianes (menu 7.6) ----
TG_STATE = {"Thargoid_Probing": "ALERTA", "Thargoid_Harvest": "INVASIÓN", "Thargoid_Controlled": "CONTROLADO",
            "Thargoid_Stronghold": "BASTIÓN", "Thargoid_Recovery": "RECUPERACIÓN"}
alien = {"tgwar": None, "tgk": 0, "tgb": 0}
alien_seen = set()
alien_log = set()

def handle_alien(e):
    ev = e.get("event") or ""
    if ev == "LoadGame":
        alien.update(tgk=0, tgb=0)
    elif ev in ("FSDJump", "Location", "CarrierJump"):
        w = e.get("ThargoidWar") or {}
        st = TG_STATE.get(w.get("CurrentState"), "")
        alien["tgwar"] = {"state": st, "progress": w.get("WarProgress"), "ports": w.get("RemainingPorts"),
                          "time": w.get("EstimatedRemainingTime"), "won": w.get("SuccessStateReached")} if st else None
        if st and ev == "FSDJump":
            note("tgwar", f"{st}|{w.get('WarProgress') or 0}|{w.get('RemainingPorts') or ''}|{w.get('EstimatedRemainingTime') or ''}")
    elif ev in ("SAASignalsFound", "FSSBodySignals") and e.get("BodyName"):
        for sg in e.get("Signals") or []:
            t = sg.get("Type") or ""
            kind = "THARGOIDES" if "Thargoid" in t else "GUARDIANES" if "Guardian" in t else None
            if kind and (e["BodyName"], kind) not in alien_seen:
                alien_seen.add((e["BodyName"], kind))
                note("alien", f"{kind}|{sg.get('Count', 0)}|{e['BodyName']}")
    elif ev == "FactionKillBond" and "thargoid" in (e.get("VictimFaction") or "").lower():
        alien["tgk"] += 1
        alien["tgb"] += e.get("Reward") or 0
    if ev not in alien_log and any(k in ev for k in ("Thargoid", "Hyperdict", "Guardian")):
        alien_log.add(ev)
        print("EVENTO NUEVO ALIEN:", json.dumps(e)[:400], flush=True)

def alien_pkt():
    tg, gd = [], []
    for k, (n, c) in mats.items():
        if not c:
            continue
        if k.startswith("tg_") or k.startswith("unknown"):
            tg.append([n[:26], c])
        elif k.startswith("guardian_") or k.startswith("ancient"):
            gd.append([n[:26], c, k])
    bp = {k: next((c for n, c, kk in gd if kk == f"guardian_{k}blueprint"), 0) for k in ("module", "weapon", "vessel")}
    return {"tgwar": alien["tgwar"], "tgk": alien["tgk"], "tgb": alien["tgb"],
            "tg": sorted(tg, key=lambda x: -x[1])[:12], "gd": sorted([g[:2] for g in gd], key=lambda x: -x[1])[:12], "bp": bp}

# ---- diario de exploracion, ruta inteligente, datos en riesgo, distancia a casa ----
exd = {}
jump_ts = []
risk_step = [0]
last_station_pos = [None]

def exd_reset():
    exd.clear()
    exd.update(systems=set(), first=0, scanned=0, mapped=0, first_mapped=0, bio=0, signals=0, start=time.time())

exd_reset()

def handle_exdiary(e):
    ev = e.get("event")
    if ev == "LoadGame":
        exd_reset(); risk_step[0] = 0
    elif ev == "FSDJump":
        exd["systems"].add(e.get("StarSystem"))
        t = iso2epoch(e.get("timestamp"))
        if t:
            jump_ts.append(t); del jump_ts[:-12]
    elif ev == "Scan" and ("PlanetClass" in e or "StarType" in e) and e.get("ScanType") != "NavBeaconDetail":
        exd["scanned"] += 1
        if e.get("WasDiscovered") is False:
            exd["first"] += 1
    elif ev == "SAAScanComplete":
        exd["mapped"] += 1
        b = explo["bodies"].get(e.get("BodyName"))
        if b and b["raw"].get("WasMapped") is False:
            exd["first_mapped"] += 1
    elif ev == "ScanOrganic" and e.get("ScanType") == "Analyse":
        exd["bio"] += 1
    elif ev == "Docked":
        last_station_pos[0] = (info.get("starpos"), e.get("StationName"))
    elif ev == "FSSDiscoveryScan" and LIVE[0]:
        known = len([o for o in edsm["orbits"] if o.get("name")]) if edsm["system"] == explo["system"] else None
        note("honk", f"{e.get('BodyCount', 0)}|{e.get('NonBodyCount', 0)}|{'' if known is None else known}")

def routeinfo_pkt():
    ahead = route_ahead()
    if not ahead:
        return None
    gaps = [b - a for a, b in zip(jump_ts, jump_ts[1:]) if 0 < b - a < 600]
    avg = sum(gaps) / len(gaps) if gaps else None
    neu = next((i + 1 for i, (_, c) in enumerate(ahead) if c == "N"), None)
    return {"eta": round(avg * len(ahead)) if avg else None, "neutron": neu,
            "nonscoop": sum(1 for _, c in ahead if not scoopable(c))}

def exdiary_pkt():
    pos = info.get("starpos")
    dsol = math.dist(pos, (0, 0, 0)) if pos else None
    lsp, lsn = last_station_pos[0] or (None, None)
    dst = math.dist(pos, lsp) if pos and lsp else None
    return {"systems": len(exd["systems"]), "first": exd["first"], "scanned": exd["scanned"], "mapped": exd["mapped"],
            "first_mapped": exd["first_mapped"], "bio": exd["bio"], "ly": round(sess.get("ly", 0)) if sess else 0,
            "unsold": round(sum(unsold.values())), "unsold_bio": round(bio.get("unsold_cr", 0)), "dsol": dsol, "dst": dst, "stname": lsn,
            "start": exd["start"], "signals": exd.get("signals", 0)}

def check_risk():
    if not LIVE[0]:
        return
    tot = sum(unsold.values()) + bio.get("unsold_cr", 0)
    step = int(tot // 50_000_000)
    if step > risk_step[0]:
        risk_step[0] = step
        note("risk", f"{round(tot)}")
    elif step < risk_step[0]:
        risk_step[0] = step

def fetch_edsm(system, force=False):
    if not system or (system == edsm["system"] and not force):
        return
    edsm.update(system=system, orbits=[], status="consultando", failt=0)
    threading.Thread(target=fetch_st_types, args=(system,), daemon=True).start()
    try:
        url = "https://www.edsm.net/api-system-v1/bodies?systemName=" + urllib.parse.quote(system)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ElitePanel"}), timeout=30) as r:
            data = json.loads(r.read().decode("utf-8") or "{}")
    except Exception as ex:
        blk = "timed out" in str(ex).lower() or "10060" in str(ex) or "unreachable" in str(ex).lower()
        edsm.update(status="bloqueado" if blk else "error", failt=time.time())
        print("EDSM:", ex, "(¿bloqueo de LaLiga? reintento en 10 min)" if blk else "", flush=True)
        arrival_note(system, None); return
    out = []
    for b in (data.get("bodies") if isinstance(data, dict) else None) or []:
        sub = b.get("subType") or ""
        fake = {"BodyName": b.get("name"), "WasDiscovered": True, "WasMapped": True}
        if b.get("type") == "Star":
            st = EDSM_STAR.get(sub)
            if not st:
                if sub.startswith("White Dwarf"):
                    st = sub[sub.find("(") + 1:sub.find(")")] if "(" in sub else "D"
                else:
                    st = sub.split(" ")[0] if sub else "?"
            fake.update(StarType=st, StellarMass=b.get("solarMasses", 1))
            radius = (b.get("solarRadius") or 0) * 696340
        else:
            pc = EDSM_PLANET.get(sub) or (sub.replace("Class", "Sudarsky class") if "gas giant" in sub else sub)
            fake.update(PlanetClass=pc, MassEM=b.get("earthMasses", 1),
                        TerraformState="Terraformable" if (b.get("terraformingState") or "").startswith("Candidate") else "")
            radius = b.get("radius") or 0
        o = {"id": b.get("bodyId"), "t": edsm_epoch(b.get("updateTime")), "src": "edsm", "g": b.get("gravity"),
             "name": b.get("name"), "cls": body_label(fake), "dist": round(b.get("distanceToArrival") or 0),
             "first": False, "mapped": False, "value": round(body_value(fake)), "r": round(radius),
             "land": b.get("isLandable"), "tf": bool(fake.get("TerraformState")),
             "star": fake.get("StarType"), "pc": fake.get("PlanetClass"), "rings": bool(b.get("rings")),
             "par": [[k, v] for p in b.get("parents") or [] for k, v in p.items()]}
        for k, src, mult in (("a", "semiMajorAxis", 1.495978707e11), ("e", "orbitalEccentricity", 1),
                             ("i", "orbitalInclination", 1), ("w", "argOfPeriapsis", 1), ("W", "ascendingNode", 1),
                             ("P", "orbitalPeriod", 86400), ("M", "meanAnomaly", 1)):
            if b.get(src) is not None:
                o[k] = b[src] * mult
        out.append(o)
    if edsm["system"] == system:
        edsm.update(orbits=out[:150], status=f"{len(out)} cuerpos")
        print(time.strftime("%H:%M:%S"), f"EDSM: {system}: {len(out)} cuerpos", flush=True)
        arrival_note(system, len(out))

def parse_lines(lines):
    for line in lines:
        try:
            e = json.loads(line)
            handle(e)
            handle_extra(e)
            handle_more(e)
            handle_bio(e)
            handle_live(e)
            handle_alerts(e)
            handle_mats(e)
            handle_carrier(e)
            handle_market(e)
            handle_rings(e)
            handle_settlements(e)
            handle_sysinfo(e)
            handle_sysbio(e)                                   # v1.0b24
        except Exception:
            continue

def startup_scan():
    """Lee los journals de los ultimos dias para recuperar misiones activas."""
    global jfile, jpos
    files = sorted(glob.glob(os.path.join(DIR, "Journal.*.log")), key=os.path.getmtime)
    limit = time.time() - MISSION_DAYS * 86400
    for p in [f for f in files if os.path.getmtime(f) > limit]:
        with open(p, "rb") as f:
            data = f.read()
        cut = data.rfind(b"\n") + 1
        lines = data[:cut].decode("utf-8", "ignore").splitlines()
        parse_lines(lines)
        jfile, jpos = p, cut
    if jfile:
        for line in lines[-15:]:
            send({"log": line})
    load_route(); load_cargo()

def tail_journal():
    global jfile, jpos
    files = sorted(glob.glob(os.path.join(DIR, "Journal.*.log")), key=os.path.getmtime)
    if not files:
        return
    if files[-1] != jfile:
        jfile, jpos = files[-1], 0
    with open(jfile, "rb") as f:
        f.seek(jpos)
        data = f.read()
    cut = data.rfind(b"\n") + 1
    jpos += cut
    lines = data[:cut].decode("utf-8", "ignore").splitlines()
    for line in lines:
        send({"log": line})
    parse_lines(lines)

def route_ahead():
    names = [n for n, _ in route]
    if info["system"] in names:
        return route[names.index(info["system"]) + 1:]
    return route


# ---------- v0.77: teclas del juego (ficheros .binds) ----------
BINDS_FILE = ""      # vacio = el que use el juego; o la ruta completa de un .binds
BINDS_DIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Frontier Developments", "Elite Dangerous",
                         "Options", "Bindings")
EK = {"Period": ".", "Comma": ",", "Minus": "-", "Equals": "=", "LeftBracket": "[", "RightBracket": "]",
      "BackSlash": "\\", "SemiColon": ";", "Apostrophe": "'", "Grave": "`", "Slash": "/", "Space": "Space",
      "Tab": "Tab", "Enter": "Enter", "Backspace": "Backspace", "Escape": "Esc", "Insert": "Insert",
      "Home": "Home", "PageUp": "PageUp", "Delete": "Delete", "End": "End", "PageDown": "PageDown",
      "UpArrow": "Up", "DownArrow": "Down", "LeftArrow": "Left", "RightArrow": "Right",
      "Numpad_Add": "KPAdd", "Numpad_Subtract": "KPSub", "Numpad_Multiply": "KPMul", "Numpad_Divide": "KPDiv",
      "Numpad_Decimal": "KPDec", "Numpad_Enter": "KPEnter"}
EMOD = {"LeftShift": "Shift", "RightShift": "Shift", "LeftControl": "Ctrl", "RightControl": "Ctrl",
        "LeftAlt": "Alt", "RightAlt": "AltGr"}
binds = {"path": None, "mtime": 0, "t": 0, "pkt": None}

def ek(name):
    n = (name or "").replace("Key_", "", 1)
    if len(n) == 1 and (n.isalpha() or n.isdigit()):
        return n.lower()
    if n[:1] == "F" and n[1:].isdigit():
        return n
    if n.startswith("Numpad_") and n[7:].isdigit():
        return "KP" + n[7:]
    return EK.get(n)

def binds_path():
    if BINDS_FILE:
        return BINDS_FILE
    preset = None
    # teclas_preset.txt (junto al sender): el nombre de tu perfil de controles, p. ej. ortem
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "teclas_preset.txt"), encoding="utf-8-sig") as f:
            preset = next((l.strip() for l in f if l.strip() and not l.strip().startswith("#")), None)
    except OSError:
        pass
    for st in ("StartPreset.4.start", "StartPreset.start"):
        if preset:
            break
        try:
            raw = open(os.path.join(BINDS_DIR, st), "rb").read()
            txt = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", "ignore")
            names = [l.strip() for l in txt.splitlines() if l.strip()]
            if names:
                preset = max(set(names), key=names.count)      # el que mas se repite (nave, SRV, a pie...)
        except OSError:
            pass
    files = glob.glob(os.path.join(BINDS_DIR, "*.binds"))
    if preset:
        mine = [f for f in files if os.path.basename(f).split(".")[0] == preset]
        if mine:
            return max(mine, key=os.path.getmtime)
    return max(files, key=os.path.getmtime) if files else None

def binds_read(path):
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot()
    keys, bad, used = {}, {}, set()
    for e in root:
        for side in ("Primary", "Secondary"):
            b = e.find(side)
            if b is None or b.get("Device") != "Keyboard" or not b.get("Key"):
                continue
            mods = [m for m in b.findall("Modifier")]
            if any(m.get("Device") != "Keyboard" for m in mods):
                continue
            mk = [EMOD.get((m.get("Key") or "").replace("Key_", "", 1)) for m in mods]
            k = ek(b.get("Key"))
            if k is None or None in mk:
                bad.setdefault(e.tag, b.get("Key"))
                continue
            combo = "+".join(sorted(set(mk)) + [k])
            used.add(combo)
            keys.setdefault(e.tag, combo)            # la principal manda; si no hay, la secundaria
    cand = [f"F{i}" for i in range(5, 13)] + [f"Ctrl+F{i}" for i in range(1, 13)] + \
           [f"Shift+F{i}" for i in range(1, 13)] + [f"Ctrl+{c}" for c in "bhjkoptuvxz"]
    free = [c for c in cand if c not in used][:12]
    return {"file": os.path.basename(path), "keys": keys, "bad": bad, "free": free}

def binds_pkt():
    now = time.time()
    if now - binds["t"] < 30:
        return binds["pkt"]
    binds["t"] = now
    try:
        p = binds_path()
        if not p:
            return binds["pkt"]
        m = os.path.getmtime(p)
        if p != binds["path"] or m != binds["mtime"]:
            binds["pkt"] = binds_read(p)
            binds.update(path=p, mtime=m)
            print("Teclas del juego:", os.path.basename(p), len(binds["pkt"]["keys"]), "acciones con tecla", flush=True)
    except Exception as e:
        print("No leo las teclas del juego:", e, flush=True)
    return binds["pkt"]


# ---------- v0.81: Inara (solo lectura; lo que sube a Inara lo hace EDMC) ----------
INARA_URL = "https://inara.cz/inapi/v1/"
INARA_APP = "PanelEliteRPi"
INARA_EVERY = 3600                     # como mucho una vez por hora (Inara pide no saturarla)
HERE = os.path.dirname(os.path.abspath(__file__))
inara = {"ok": False, "err": "", "t": 0, "me": None, "others": [], "next": 0}

def _inara_txt(name):
    try:
        with open(os.path.join(HERE, name), encoding="utf-8-sig") as f:
            return [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
    except OSError:
        return []

def _inara_trim(p):
    sq = p.get("commanderSquadron") or {}
    ship = p.get("commanderMainShip") or {}
    return {"name": p.get("commanderName") or p.get("userName") or "",
            "ranks": [[r.get("rankName"), r.get("rankValue"), r.get("rankProgress")] for r in p.get("commanderRanksPilot") or []],
            "power": p.get("preferredPowerName") or "", "alleg": p.get("preferredAllegianceName") or "",
            "role": p.get("preferredGameRole") or "",
            "ship": ship.get("shipType") or "", "shipname": ship.get("shipName") or "",
            "squad": sq.get("squadronName") or sq.get("SquadronName") or "",
            "sqrank": sq.get("squadronMemberRank") or sq.get("SquadronMemberRank") or "",
            "sqn": sq.get("squadronMembersCount") or sq.get("SquadronMembersCount"),
            "url": p.get("inaraURL") or "", "avatar": p.get("avatarImageURL") or ""}

def inara_fetch():
    key = (_inara_txt("inara_clave.txt") or [""])[0]
    if not key:
        inara.update(ok=False, err="sin clave (inara_clave.txt)")
        return
    others = _inara_txt("inara_cmdrs.txt")[:30]
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    evs = [{"eventName": "getCommanderProfile", "eventTimestamp": ts, "eventData": {}}]
    evs += [{"eventName": "getCommanderProfile", "eventTimestamp": ts, "eventData": {"searchName": n}} for n in others]
    hdr = {"appName": INARA_APP, "appVersion": "0.81", "isBeingDeveloped": True, "APIkey": key}
    if ranks.get("cmdr"):
        hdr["commanderName"] = ranks["cmdr"]
    req = urllib.request.Request(INARA_URL, data=json.dumps({"header": hdr, "events": evs}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "PanelEliteRPi/0.81"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.load(r)
    except Exception as e:
        inara.update(ok=False, err=str(e)[:60])
        return
    h = res.get("header") or {}
    if h.get("eventStatus") not in (200, 202):
        inara.update(ok=False, err=str(h.get("eventStatusText") or h.get("eventStatus"))[:60])
        return
    out = []
    for ev in res.get("events") or []:
        out.append(_inara_trim(ev.get("eventData") or {}) if ev.get("eventStatus") in (200, 202) else None)
    me = out[0] if out else None
    inara.update(ok=me is not None, err="" if me else "perfil no encontrado", t=time.time(), me=me,
                 others=[o for o in out[1:] if o])
    print("Inara:", "perfil leído" if me else inara["err"], f"(+{len(inara['others'])} CMDR)", flush=True)

def inara_loop():
    time.sleep(20)                        # primero que el journal diga quien eres
    while True:
        try:
            inara_fetch()
        except Exception as e:
            inara.update(ok=False, err=str(e)[:60])
        time.sleep(INARA_EVERY if inara["ok"] else 600)

def inara_pkt():
    return {k: inara[k] for k in ("ok", "err", "t", "me", "others")}

threading.Thread(target=inara_loop, daemon=True).start()


# ---------- v0.84: cierre de emergencia del juego (orden del panel) ----------
KILL_PORT, KILL_MSG = 5006, b"ELITEPANEL-KILL"
killres = {"seq": 0, "ok": False, "msg": ""}

def kill_game():
    import subprocess
    try:
        r = subprocess.run(["taskkill", "/IM", "EliteDangerous64.exe", "/F"], capture_output=True, text=True,
                           timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ok = r.returncode == 0
        msg = "Elite Dangerous cerrado" if ok else (r.stderr or r.stdout or "no estaba abierto").strip()[:60]
    except Exception as e:
        ok, msg = False, str(e)[:60]
    killres.update(seq=killres["seq"] + 1, ok=ok, msg=msg)
    print(time.strftime("%H:%M:%S"), "CIERRE DE EMERGENCIA:", msg, flush=True)
    send({"killres": dict(killres)})

def kill_loop():
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.bind(("0.0.0.0", KILL_PORT))
    except OSError as e:
        print("Cierre de emergencia no disponible:", e, flush=True)
        return
    while True:
        try:
            data, addr = so.recvfrom(256)
        except OSError:
            continue
        if addr[0] == PI_IP and data.strip() == KILL_MSG:
            kill_game()
        elif addr[0] == PI_IP and data.strip() == b"ELITEPANEL-LEDGERCLR":
            ledger["bonds"].clear(); ledger["bounties"].clear(); ledger_save()
            v096["uncl_t0"] = None; _v096_save()
            print(time.strftime("%H:%M:%S"), "Recompensas sin cobrar: borradas desde el panel", flush=True)
        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-CLIP|"):
            threading.Thread(target=clip_copy, args=(data[16:].decode("utf-8", "ignore")[:120],), daemon=True).start()
        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-AUTOSALTO|"):                     # v1.0b23
            threading.Thread(target=autosalto_orden, args=(data[21:].decode("utf-8", "ignore").strip(),), daemon=True).start()
        elif addr[0] == PI_IP and data.startswith(b"ELITEPANEL-KEYS|"):
            keys_ = data[16:].decode("utf-8", "ignore").split(",")
            threading.Thread(target=press_keys, args=(keys_,), daemon=True).start()


# ---------- teclas por la red (Pi sin teclado USB) ----------
SC = {**{c: v for c, v in zip("qwertyuiop", range(0x10, 0x1A))}, **{c: v for c, v in zip("asdfghjkl", range(0x1E, 0x27))},
      **{c: v for c, v in zip("zxcvbnm", range(0x2C, 0x33))},
      **{str(n): 0x01 + n for n in range(1, 10)}, "0": 0x0B,
      **{f"F{n}": 0x3A + n for n in range(1, 11)}, "F11": 0x57, "F12": 0x58,
      ".": 0x34, ",": 0x33, "-": 0x0C, "=": 0x0D, "[": 0x1A, "]": 0x1B, "\\": 0x2B, ";": 0x27, "'": 0x28, "`": 0x29,
      "/": 0x35, "Tab": 0x0F, "Space": 0x39, "Enter": 0x1C, "Esc": 0x01, "Backspace": 0x0E,
      "KP7": 0x47, "KP8": 0x48, "KP9": 0x49, "KP4": 0x4B, "KP5": 0x4C, "KP6": 0x4D, "KP1": 0x4F, "KP2": 0x50,
      "KP3": 0x51, "KP0": 0x52, "KPDec": 0x53, "KPMul": 0x37, "KPSub": 0x4A, "KPAdd": 0x4E}
SC_EXT = {"Insert": 0x52, "Home": 0x47, "PageUp": 0x49, "Delete": 0x53, "End": 0x4F, "PageDown": 0x51,
          "Right": 0x4D, "Left": 0x4B, "Down": 0x50, "Up": 0x48, "KPDiv": 0x35, "KPEnter": 0x1C}
SC_MOD = {"Ctrl": (0x1D, False), "Shift": (0x2A, False), "Alt": (0x38, False), "AltGr": (0x38, True)}
keys_lock = threading.Lock()

def _send_sc(code, ext, up):
    import ctypes
    from ctypes import wintypes
    class KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]
    class _U(ctypes.Union):
        _fields_ = [("ki", KI), ("pad", ctypes.c_byte * 32)]
    class INP(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _U)]
    fl = 0x0008 | (0x0001 if ext else 0) | (0x0002 if up else 0)        # SCANCODE | EXTENDED | KEYUP
    i = INP(type=1, u=_U(ki=KI(0, code, fl, 0, 0)))
    ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(INP))

def press_keys(keys):
    """'Ctrl+Shift+F1' etc. Se pulsan como un teclado fisico (el juego las lee igual)."""
    if not sys.platform.startswith("win"):
        print("Teclas por red: solo en Windows", flush=True); return
    with keys_lock:
        for k in keys:
            *mods, key = (k or "").split("+")
            if key in SC:
                code, ext = SC[key], False
            elif key in SC_EXT:
                code, ext = SC_EXT[key], True
            else:
                print("Tecla desconocida:", k, flush=True); continue
            ms = [SC_MOD[m] for m in mods if m in SC_MOD]
            for c, e in ms:
                _send_sc(c, e, False); time.sleep(0.02)
            _send_sc(code, ext, False); time.sleep(0.08)
            _send_sc(code, ext, True)
            for c, e in reversed(ms):
                time.sleep(0.02); _send_sc(c, e, True)
            time.sleep(0.12)

threading.Thread(target=kill_loop, daemon=True).start()


# ---------- v1.0b23: AUTOSALTO desde el panel (el autosalto es otro programa: repo autosalto-elite) ----------
AUTOSALTO_PY = r"F:\autosalto\autosalto.py"   # donde esta el autosalto en este PC
AUTOSALTO_PORT, AUTOSALTO_LOG = 47806, 47805     # ordenes al autosalto / registro hacia la Pi
autosalto_proc = [None]

# ---- v1.0b28: el autosalto se busca solo, se le pone la IP de la Pi y se arranca con las casillas del lanzador ----
AS28 = {"buscado": 0.0, "firma": None, "dicho": None}
ASC = {"firma": None, "v": {}}                   # ajustes del autosalto (autosalto.py + mis_ajustes.json)

def _as_bases():
    """Dónde se buscan carpetas «autosalto»: los discos fijos, junto al sender y las carpetas de siempre del usuario."""
    casa = os.path.expanduser("~")
    out = [os.path.dirname(HERE), os.path.dirname(os.path.dirname(HERE)), HERE, casa]
    out += [os.path.join(casa, *p) for p in (("Desktop",), ("Documents",), ("Downloads",), ("OneDrive", "Desktop"),
                                             ("OneDrive", "Escritorio"), ("OneDrive", "Documentos"))]
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            m = k.GetLogicalDrives()
            out += [f"{chr(65 + i)}:\\" for i in range(26) if m >> i & 1 and k.GetDriveTypeW(f"{chr(65 + i)}:\\") == 3]
        except Exception:
            out += [f"{c}:\\" for c in "CDEF" if os.path.isdir(f"{c}:\\")]
    return list(dict.fromkeys(os.path.normpath(b) for b in out))

def _as_carpetas(base):
    try:
        with os.scandir(base) as it:
            return [e.path for e in it if "autosalto" in e.name.lower() and e.is_dir()]
    except OSError:
        return []

def _as_uso(py):
    """Cuándo se usó ese autosalto por última vez: (última señal de uso, fecha del programa)."""
    d = os.path.dirname(py)
    def t(n):
        try:
            return os.path.getmtime(os.path.join(d, n))
        except OSError:
            return 0.0
    return max(t("autosalto_activo.json"), t("autosalto_fin.json"), t("registro_saltos.csv")), t("autosalto.py")

def as_busca():
    """Deja en AUTOSALTO_PY el autosalto de este PC. Si hay varias copias, la que se ha usado la última."""
    global AUTOSALTO_PY
    AS28["buscado"] = time.time()
    hay = [AUTOSALTO_PY] if os.path.isfile(AUTOSALTO_PY) else []
    for b in _as_bases():
        for c in _as_carpetas(b):
            for d in [c] + _as_carpetas(c):              # también la carpeta dentro de la carpeta de un zip
                py = os.path.join(d, "autosalto.py")
                if os.path.isfile(py) and not any(os.path.normcase(py) == os.path.normcase(h) for h in hay):
                    hay.append(py)
    if not hay:
        return False
    mejor = max(hay, key=_as_uso)
    if mejor != AUTOSALTO_PY or AS28["dicho"] != mejor:
        AS28["dicho"] = mejor
        AUTOSALTO_PY = mejor
        print(time.strftime("%H:%M:%S"), "AUTOSALTO en", os.path.dirname(mejor), as_cfg(os.path.dirname(mejor)).get("VERSION", ""),
              f"(hay {len(hay)} copias: uso la última que has usado)" if len(hay) > 1 else "", flush=True)
    return True

def as_cfg(dirp):
    """Ajustes del autosalto que interesan aquí: los de autosalto.py y, por encima, los de mis_ajustes.json."""
    import ast, re
    firma = [dirp]
    for n in ("autosalto.py", "mis_ajustes.json"):
        try:
            st_ = os.stat(os.path.join(dirp, n))
            firma.append((st_.st_mtime_ns, st_.st_size))
        except OSError:
            firma.append(None)
    if firma == ASC["firma"]:
        return ASC["v"]
    v = {}
    try:
        with open(os.path.join(dirp, "autosalto.py"), encoding="utf-8", errors="replace") as f:
            txt = f.read()
        for k in ("VERSION", "IP_PANEL", "PANEL", "REPOSTAR", "REPOSTAR_SI", "REPOSTAR_SPANSH"):
            m = re.search(rf"^{k}[ \t]*=[ \t]*([^#\r\n]+)", txt, re.M)
            if m:
                try:
                    v[k] = ast.literal_eval(m.group(1).strip())
                except (ValueError, SyntaxError):
                    pass
    except OSError:
        pass
    mio = _asv_json(os.path.join(dirp, "mis_ajustes.json"))
    if isinstance(mio, dict):
        v.update({k: x for k, x in mio.items() if k in v})
    ASC["firma"], ASC["v"] = firma, v
    return v

def as_activo():
    """True si el autosalto está en marcha en este PC (escribe autosalto_activo.json cada segundo)."""
    try:
        return time.time() - os.path.getmtime(os.path.join(os.path.dirname(AUTOSALTO_PY), "autosalto_activo.json")) < 5
    except OSError:
        return False

def as_ip():
    """IP_PANEL del autosalto = la Pi a la que manda este sender. Se escribe en su mis_ajustes.json (lo lee al arrancar)."""
    ip, d = PI_IP, os.path.dirname(AUTOSALTO_PY)
    f = os.path.join(d, "mis_ajustes.json")
    if not ip or not os.path.isfile(AUTOSALTO_PY) or not panel_contesta(time.time()):
        return                                           # hasta que el panel no conteste, esa IP no es segura
    try:
        st_ = os.stat(f)
        firma = (ip, f, st_.st_mtime_ns, st_.st_size)
    except OSError:
        firma = (ip, f, None)
    if firma == AS28["firma"]:
        return
    v = as_cfg(d)
    ahora = v.get("IP_PANEL")
    if "IP_PANEL" not in v or ahora == ip or not str(ahora).replace(".", "").isdigit():
        AS28["firma"] = firma                            # ya la tiene, o es de otra versión que lo hace de otra forma
        return
    txt = ""
    try:
        if firma[2] is not None:
            with open(f, encoding="utf-8") as fh:
                txt = fh.read()
        j = json.loads(txt) if txt.strip() else {}
        if not isinstance(j, dict):
            raise ValueError("no es una lista de ajustes")
    except (OSError, ValueError) as e:
        AS28["firma"] = firma
        autosalto_msg(f"no puedo leer mis_ajustes.json ({str(e)[:50]}): pon IP_PANEL {ip} en el lanzador, Mis datos")
        return
    j["IP_PANEL"] = ip
    try:
        if txt:
            with open(f + ".bak", "w", encoding="utf-8") as fh:
                fh.write(txt)
        with open(f + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(j, fh, ensure_ascii=False, indent=2 if "\n" in txt.strip() else None)
        os.replace(f + ".tmp", f)
    except OSError as e:
        print("AUTOSALTO: no puedo escribir mis_ajustes.json:", e, flush=True)
        return                                           # lo tendrá abierto el lanzador: a la próxima vuelta
    autosalto_msg(f"IP del panel puesta en el autosalto: {ip} (antes {ahora})"
                  + (": ciérralo y ábrelo para que valga" if as_activo() else ""))

def as_casillas():
    """(python, opciones) con las que el lanzador lo arrancó la última vez; opciones = None si no las guarda."""
    j = _asv_json(os.path.join(os.path.dirname(AUTOSALTO_PY), "autosalto_arranque.json"))
    j = j if isinstance(j, dict) else {}
    a = j.get("args")
    if not isinstance(a, list):
        return sys.executable, None
    no = ("--panel", "--reanudar", "--calibrar", "--modulos", "--crear-binds", "--reparar-ya", "--ecs-prueba")
    a = [str(x) for x in a if str(x) not in no and not str(x).startswith("--prueba")]
    exe = str(j.get("exe") or "")
    base = os.path.basename(exe.replace("\\", "/")).lower()
    if base.startswith("pythonw"):                       # con ventana, para poder leer un error al arrancar
        exe = exe[:-len(base)] + "python" + base[7:]
    if not base.startswith("python") or not os.path.isfile(exe):
        exe = sys.executable
    return exe, a

def as_vigila():
    """Hilo: busca el autosalto al arrancar (y cada media hora si no está en marcha: puede haber una copia más nueva en
    otra carpeta) y mantiene su IP_PANEL al día."""
    while True:
        try:
            if not AS28["buscado"] or (time.time() - AS28["buscado"] > 1800 and not as_activo()):
                as_busca()
            as_ip()
        except Exception as e:
            print("AUTOSALTO:", type(e).__name__, e, flush=True)
        time.sleep(5)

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
        if not os.path.isfile(AUTOSALTO_PY) and not as_busca():
            autosalto_msg("no encuentro la carpeta del autosalto (pon su ruta en AUTOSALTO_PY, en elite_sender.py)"); return
        as_ip()
        exe, casillas = as_casillas()
        try:
            # ventana propia; si el autosalto falla al arrancar se queda abierta para leer el error
            autosalto_proc[0] = subprocess.Popen(["cmd", "/c", exe, AUTOSALTO_PY, *(casillas or []), "--panel", "||", "pause"],
                                                 cwd=os.path.dirname(AUTOSALTO_PY),
                                                 creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            autosalto_msg("arrancando SIN las casillas del lanzador (neutrones, reparar...): hace falta la beta 156"
                          if casillas is None else "arrancando como el lanzador: " + (" ".join(casillas) or "sin casillas"))
        except Exception as e:
            autosalto_msg("no se pudo arrancar: " + str(e)[:80])
    elif orden == "PARAR":
        try:
            so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            so.sendto(b"PARAR", ("127.0.0.1", AUTOSALTO_PORT)); so.close()
            autosalto_msg("orden PARAR enviada")
        except OSError as e:
            autosalto_msg("no se pudo parar: " + str(e)[:60])


# ---------- v1.0b26: VIAJES Y RUTAS del autosalto (lo mismo que la pestaña VIAJE del lanzador) ----------
ASV_ARCH = ("registro_saltos.csv", "ruta_spansh.csv", "spansh_progreso.json", "viaje_fin.json", "ruta_id.json",
            "autosalto_fin.json", "autosalto.py", "mis_ajustes.json")
ASV_FILAS = 30                                   # saltos que van a la Pi (los más nuevos) en cada modo
ASV = {"t": 0.0, "firma": None, "pkt": None}

def _asv_json(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}

def _asv_num(x, tipo=float):
    try:
        return tipo(float(str(x).replace(",", ".")))
    except (TypeError, ValueError):
        return None

def _asv_spansh(dirp):
    import csv
    try:
        with open(os.path.join(dirp, "ruta_spansh.csv"), encoding="utf-8-sig", newline="") as f:
            filas = [x for x in csv.reader(f) if x and x[0].strip()]
    except OSError:
        return []
    return [x[0].strip() for x in filas if x[0].strip().lower() not in ("system name", "sistema")]

# ---- v1.0b28 ----
def _asv_puntos(dirp):
    """Por cada punto de la ruta de Spansh: (es de neutrones, saltos para llegar a él); None lo que no traiga el CSV."""
    import csv
    try:
        with open(os.path.join(dirp, "ruta_spansh.csv"), encoding="utf-8-sig", newline="") as f:
            filas = [x for x in csv.reader(f) if x and x[0].strip()]
    except OSError:
        return []
    cab = [c.strip().lower() for c in filas[0]] if filas and filas[0][0].strip().lower() in ("system name", "sistema") else []
    col = lambda n: cab.index(n) if n in cab else None
    cn, cs = col("neutron star"), col("jumps")
    out = []
    for x in filas[1 if cab else 0:]:
        n = x[cn].strip().lower() in ("yes", "true", "1", "si", "sí") if cn is not None and cn < len(x) else None
        k = _asv_num(x[cs], int) if cs is not None and cs < len(x) else None
        out.append((n, k))
    return out

def _asv_media(filas, rut, sob):
    """Segundos que tarda un salto con (o sin) sobrecarga: la media de esta ruta, que pesa más cuantos más saltos lleve,
    con la de los últimos 150. Tope de 600 s por salto, para que una pausa no la estropee."""
    m = lambda L: sum(min(f["seg"], 600) for f in L) / len(L)
    g = [f for f in filas if f["s"] == sob and f["seg"]][-150:]
    a = [f for f in rut if f["s"] == sob and f["seg"]]
    if not g:
        return 170.0 if sob else 65.0
    w = len(a) / (len(a) + 20.0)
    return (w * m(a) if a else 0.0) + (1 - w) * m(g)

def _asv_llegada(f):
    """Epoch del salto apuntado en el registro (la fecha es la del comienzo del viaje; de madrugada, la del día siguiente)."""
    try:
        t = time.mktime(time.strptime(f["viaje"][:10] + " " + f["hora"], "%Y-%m-%d %H:%M:%S"))
        return t + 86400 if f["hora"][:5] < f["viaje"][11:16] else t
    except (ValueError, KeyError, OverflowError):
        return None

def _asv_falta(dirp, filas, rut, sp, i):
    """Lo que falta de TODA la ruta: {n: saltos, s: segundos desde que se llegó aquí, u: lo que suele durar el salto de
    ahora, l: cuándo se llegó aquí}. Los saltos que salen de una N (con sobrecarga) tardan casi el triple y se cuentan
    aparte. Con los 1.020 saltos de Ortem, un 11 % de error medio."""
    ra, aqui = route_ahead(), (info.get("system") or "").strip().lower()
    ult = filas[-1] if filas and filas[-1]["sis"].strip().lower() == aqui else None
    en_n = ((ult["est"] if ult else cur_star[0]) or "")[:1] == "N"
    usa = any(f["s"] for f in (rut or filas[-60:]))          # ¿va cargando en las estrellas de neutrones?
    if sp:
        if i + 1 >= len(sp):
            return {"n": 0, "s": 0, "u": 0, "l": None}
        pt = _asv_puntos(dirp)
        if len(pt) != len(sp):
            pt = [(None, None)] * len(sp)
        usa = usa or any(p[0] for p in pt)
        nom, sig = [x[0].strip().lower() for x in ra], sp[i + 1].strip().lower()
        n = nom.index(sig) + 1 if sig in nom else max(1, pt[i + 1][1] or 1)    # el tramo de ahora: lo que diga el juego
        sob = 1 if en_n else 0
        for k in range(i + 1, len(sp) - 1):
            n += max(1, pt[k + 1][1] or 1)
            sob += 1 if pt[k][0] is not False else 0         # sin esa columna: casi todos los puntos son de neutrones
    else:
        n = len(ra)
        sob = sum(1 for _, c in ra[:-1] if (c or "")[:1] == "N") + (1 if en_n and n else 0)
    sob = min(sob, n) if usa else 0
    ms, mn = _asv_media(filas, rut, True), _asv_media(filas, rut, False)
    return {"n": n, "s": int(sob * ms + (n - sob) * mn), "u": int(ms if en_n and usa else mn) if n else 0,
            "l": _asv_llegada(ult) if ult else None}

PARADAS_F = os.path.join(HERE, "autosalto_paradas.csv")      # historial de paradas (fecha;tipo;motivo;sistema;saltos;ruta;t)
PARADA = {"t": None, "sis": ""}

def _asv_par(dirp, filas, via):
    """Cómo acabó el autosalto: {t, tipo: destino | parado | problema, mot, sis} (autosalto_fin.json, beta 150 o más; lo
    borra él mismo al arrancar). La primera vez que se ve, se apunta en el historial."""
    j = _asv_json(os.path.join(dirp, "autosalto_fin.json"))
    if not isinstance(j, dict) or j.get("tipo") not in ("destino", "parado", "problema"):
        return None
    t = _asv_num(j.get("t")) or 0.0
    mot = " ".join(str(j.get("motivo") or "").split())[:120]
    if t != PARADA["t"]:
        if PARADA["t"] is None:                              # sender recién abierto: ¿estaba ya apuntada?
            try:
                with open(PARADAS_F, encoding="utf-8") as f:
                    u = f.read().rstrip("\n").split("\n")[-1].split(";")
                if len(u) >= 7 and abs((_asv_num(u[-1]) or 0) - t) < 1:
                    PARADA.update(t=t, sis=u[3])
            except OSError:
                pass
        if t != PARADA["t"]:
            sis = info.get("system") if LIVE[0] and time.time() - t < 300 else ""
            PARADA.update(t=t, sis=sis or (filas[-1]["sis"] if filas else ""))
            try:
                nuevo = not os.path.exists(PARADAS_F)
                with open(PARADAS_F, "a", encoding="utf-8") as f:
                    if nuevo:
                        f.write("fecha;tipo;motivo;sistema;saltos;ruta;t\n")
                    f.write(";".join([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)), j["tipo"], mot.replace(";", ","),
                                      PARADA["sis"], str(len(via)), (filas[-1]["ruta"] if filas else "").replace(";", ","),
                                      f"{t:.0f}"]) + "\n")
            except OSError as e:
                print("AUTOSALTO: no puedo escribir autosalto_paradas.csv:", e, flush=True)
    return {"t": t, "tipo": j["tipo"], "mot": mot, "sis": PARADA["sis"]}

def _asv_cfg(dirp, sp):
    """Por debajo de qué % de combustible reposta (0 = no reposta): es donde el panel pone el anillo verde."""
    v = as_cfg(dirp)
    si = [_asv_num(v.get("REPOSTAR_SI"))] + ([_asv_num(v.get("REPOSTAR_SPANSH"))] if sp else [])
    si = [x for x in si if x is not None]
    return {"ver": str(v.get("VERSION") or ""), "rep": 0 if v.get("REPOSTAR") is False else max(si) if si else None}

def _asv_resumen(filas):
    if not filas:
        return None
    seg = sum(f["seg"] or 0 for f in filas)
    al = sum(f["al"] or 0 for f in filas)
    con = [f["con"] for f in filas if f["con"] is not None]
    return {"n": len(filas), "al": round(al, 1), "seg": int(seg), "inicio": filas[0]["viaje"],
            "ses": len(dict.fromkeys(f["viaje"] for f in filas)),
            "tps": round(sum(con) / len(con), 2) if con else None,
            "rep": sum(1 for f in filas if f["r"]), "sob": sum(1 for f in filas if f["s"]),
            "fal": sum(1 for f in filas if f["f"]), "repd": sum(f["repd"] or 0 for f in filas),
            "ult": [filas[-1]["hora"], filas[-1]["sis"]]}

def _asv_lista(filas):
    return [[f["viaje"], f["hora"], f["sis"], f["est"], f["al"], f["seg"], f["comb"],
             1 if f["r"] else 0, 1 if f["s"] else 0, 1 if f["f"] else 0] for f in filas[-ASV_FILAS:]]

def asv_calcular(dirp):
    import csv
    filas = []
    try:
        with open(os.path.join(dirp, "registro_saltos.csv"), encoding="utf-8", newline="") as f:
            rr = list(csv.reader(f, delimiter=";"))
        cab = rr[0] if rr else []
        for x in rr[1:]:
            g = dict(zip(cab, x))
            if not g.get("sistema"):
                continue
            filas.append({"viaje": g.get("viaje") or "", "hora": g.get("hora") or "", "sis": g.get("sistema") or "?",
                          "est": g.get("estrella") or "", "al": _asv_num(g.get("al")), "seg": _asv_num(g.get("segundos"), int),
                          "comb": _asv_num(g.get("combustible"), int), "r": g.get("repostado") == "si",
                          "s": g.get("sobrecarga") == "si", "f": g.get("fallo") == "si",
                          "con": _asv_num(g.get("consumo")), "repd": _asv_num(g.get("reparados"), int),
                          "ruta": g.get("ruta") or ""})
    except (OSError, IndexError):
        pass
    # ruta: la de Spansh si hay CSV; si no, la trazada en el juego (como el lanzador)
    sp = _asv_spansh(dirp)
    aqui = info.get("system") or ""
    if sp:
        nombres, fuente = sp, "Spansh"
    else:
        nombres, fuente = [n for n, _ in route], "juego"
    bajas = [n.strip().lower() for n in nombres]
    i, desvio = 0, False
    if aqui.strip().lower() in bajas:
        i = bajas.index(aqui.strip().lower())
    elif sp:
        ult = (_asv_json(os.path.join(dirp, "spansh_progreso.json")).get("ultimo") or "").strip().lower()
        if ult in bajas:
            i, desvio = bajas.index(ult), True
        else:                                                # el último punto de la ruta por el que ha pasado
            i = next((bajas.index(f["sis"].strip().lower()) for f in reversed(filas[-60:])
                      if f["sis"].strip().lower() in bajas), 0)
    ruta = None
    if len(nombres) >= 2:
        ruta = {"src": fuente, "n": len(nombres) - 1, "h": i, "ahora": aqui or nombres[i], "desvio": desvio,
                "sig": nombres[i + 1] if i + 1 < len(nombres) else None, "dest": nombres[-1]}
    # nombre de la ruta en curso (como ruta_id() del autosalto)
    rid = ""
    if sp:
        rid = _asv_json(os.path.join(dirp, "ruta_id.json")).get("id") or f"{sp[0]} -> {sp[-1]}"
    elif route:
        rid = "juego -> " + route[-1][0]
    if rid and not any(f["ruta"] == rid for f in filas) and filas and filas[-1]["ruta"]:
        rid = filas[-1]["ruta"]
    via = [f for f in filas if filas and f["viaje"] == filas[-1]["viaje"]]
    rut = [f for f in filas if rid and f["ruta"] == rid]
    if ruta:
        ruta["falta"] = _asv_falta(dirp, filas, rut, sp, i)
    fin = _asv_json(os.path.join(dirp, "viaje_fin.json"))
    terminado = bool(via and fin.get("viaje") == via[-1]["viaje"])
    return {"t": time.time(), "ruta": ruta, "rid": rid, "par": _asv_par(dirp, filas, via), "cfg": _asv_cfg(dirp, sp),
            "fin": {"dest": fin.get("destino"), "hora": fin.get("hora"), "seg": fin.get("segundos")} if terminado else None,
            "viaje": {"res": _asv_resumen(via), "filas": _asv_lista(via)},
            "toda": {"res": _asv_resumen(rut), "filas": _asv_lista(rut)}}

def asv_pkt():
    """Cada 3 s: si cambia algún archivo, el sistema o la ruta del juego, lo vuelve a calcular (como el lanzador)."""
    now = time.time()
    if now - ASV["t"] < 3:
        return ASV["pkt"]
    ASV["t"] = now
    dirp = os.path.dirname(AUTOSALTO_PY)
    firma = [dirp, info.get("system"), cur_star[0], len(route), route[-1][0] if route else None]
    for n in ASV_ARCH:
        try:
            st_ = os.stat(os.path.join(dirp, n))
            firma.append((st_.st_mtime_ns, st_.st_size))
        except OSError:
            firma.append(None)
    if firma != ASV["firma"]:
        ASV["firma"] = firma
        try:
            ASV["pkt"] = asv_calcular(dirp) if os.path.isdir(dirp) else None
        except Exception as e:
            print("VIAJES DEL AUTOSALTO: no se pudo leer:", e, flush=True)
    return ASV["pkt"]


# ---------- v0.87: EDSM con reintentos, menu principal confirmado e Inara del CMDR fijado ----------
def edsm_retry():
    if edsm.get("status") in ("bloqueado", "error") and edsm.get("system") == explo["system"] \
            and edsm.get("failt") and time.time() - edsm["failt"] > 600:
        edsm["failt"] = time.time()
        threading.Thread(target=fetch_edsm, args=(explo["system"], True), daemon=True).start()

def menu_check():
    empty = not cur_st.get("Flags") and not cur_st.get("Flags2")
    p = music.get("pending")
    if p:
        if empty:
            music["pending"] = None
            if not info.get("menu"):
                info["menu"] = True
                note("mainmenu", "")
                if sess and not music["sent"]:
                    music["sent"] = True
                    sess_summary()
        elif time.time() - p > 20:
            music["pending"] = None                    # era el menu de Operations o una pantalla de carga
    if info.get("menu") and not empty:
        info["menu"] = False

INARA_CACHE_H = 72
INARA_GAP = 120                                         # como mucho una consulta de CMDR cada 2 minutos
icache = {"data": None, "last": 0.0, "queue": []}

def _icache():
    if icache["data"] is None:
        try:
            with open(os.path.join(HERE, "inara_cache.json"), encoding="utf-8") as f:
                icache["data"] = json.load(f)
        except (OSError, ValueError):
            icache["data"] = {}
    return icache["data"]

def inara_target(name):
    """Perfil de Inara de un CMDR (de la cache de 72 h); si no esta, se pide en segundo plano."""
    name = (name or "").replace("CMDR ", "").replace("Cmdr ", "").strip()
    if not name:
        return None
    c = _icache().get(name.lower())
    if c and time.time() - c.get("t", 0) < INARA_CACHE_H * 3600 and ("avatar" in (c.get("p") or {}) or (c.get("p") or {}).get("none")):
        return c.get("p")
    if name not in icache["queue"]:
        icache["queue"].append(name)
    return None

def inara_target_loop():
    while True:
        time.sleep(3)
        if not icache["queue"] or time.time() - icache["last"] < INARA_GAP:
            continue
        name = icache["queue"].pop(0)
        key = (_inara_txt("inara_clave.txt") or [""])[0]
        if not key:
            icache["queue"].clear(); continue
        icache["last"] = time.time()
        ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        body = {"header": {"appName": INARA_APP, "appVersion": "0.87", "isBeingDeveloped": True, "APIkey": key,
                           **({"commanderName": ranks["cmdr"]} if ranks.get("cmdr") else {})},
                "events": [{"eventName": "getCommanderProfile", "eventTimestamp": ts, "eventData": {"searchName": name}}]}
        try:
            req = urllib.request.Request(INARA_URL, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "User-Agent": "PanelEliteRPi/0.87"})
            with urllib.request.urlopen(req, timeout=20) as r:
                res = json.load(r)
            ev = (res.get("events") or [{}])[0]
            p = _inara_trim(ev.get("eventData") or {}) if ev.get("eventStatus") in (200, 202) else {"name": name, "none": True}
        except Exception as e:
            print("Inara (CMDR fijado):", e, flush=True)
            continue
        _icache()[name.lower()] = {"t": time.time(), "p": p}
        try:
            with open(os.path.join(HERE, "inara_cache.json"), "w", encoding="utf-8") as f:
                json.dump(icache["data"], f, ensure_ascii=False)
        except OSError:
            pass
        print("Inara: perfil de", name, "guardado", flush=True)

def target_pkt():
    if not target:
        return target
    if target.get("cmdr"):
        p = inara_target(target.get("pilot"))
        if p:
            return dict(target, inara=p)
    return target

threading.Thread(target=inara_target_loop, daemon=True).start()


# ---------- v0.88: naves (fichas guardadas en naves.json junto al sender) ----------
MOD_ES = [("hyperdrive_overcharge", "Motor FSD SCO"), ("hyperdrive", "Motor FSD"), ("engine", "Propulsores"),
          ("powerplant", "Planta de energía"), ("powerdistributor", "Distribuidor de energía"),
          ("lifesupport", "Soporte vital"), ("sensors", "Sensores"), ("fueltank", "Tanque de combustible"),
          ("armour", "Blindaje"), ("shieldgenerator", "Generador de escudos"), ("shieldcellbank", "Banco de células de escudo"),
          ("hullreinforcement", "Refuerzo de casco"), ("modulereinforcement", "Refuerzo de módulos"),
          ("guardianhullreinforcement", "Refuerzo de casco guardián"), ("guardianshieldreinforcement", "Refuerzo de escudo guardián"),
          ("guardianfsdbooster", "Potenciador FSD guardián"), ("fsdinterdictor", "Interdictor FSD"),
          ("fuelscoop", "Recogedor de combustible"), ("cargorack", "Bodega"), ("corrosionproofcargorack", "Bodega anticorrosión"),
          ("passengercabin", "Cabina de pasajeros"), ("buggybay", "Hangar de vehículos"), ("fighterbay", "Hangar de cazas"),
          ("dockingcomputer_advanced", "Ordenador de atraque avanzado"), ("dockingcomputer", "Ordenador de atraque"),
          ("supercruiseassist", "Asistente de supercrucero"), ("detailedsurfacescanner", "Escáner de superficie"),
          ("refinery", "Refinería"), ("repairer", "Unidad de reparación AFM"), ("dronecontrol", "Controlador de drones"),
          ("multidronecontrol", "Controlador de drones universal"), ("expmodulestabiliser", "Estabilizador experimental"),
          ("planetapproachsuite", "Aproximación planetaria"), ("shipdatalinkscanner", "Escáner de enlace de datos"),
          ("codexscanner", "Escáner del códice"), ("stellarbodydiscoveryscanner", "Escáner de descubrimiento (FSS)"),
          ("pulselaser", "Láser de pulsos"), ("burstlaser", "Láser de ráfagas"), ("beamlaser", "Láser de haz"),
          ("multicannon", "Multicañón"), ("cannon", "Cañón"), ("slugshot", "Cañón de fragmentación"),
          ("railgun", "Cañón de riel"), ("plasmaaccelerator", "Acelerador de plasma"), ("mininglaser", "Láser de minería"),
          ("dumbfiremissilerack", "Misiles"), ("basicmissilerack", "Misiles guiados"), ("drunkmissilerack", "Misiles en enjambre"),
          ("minelauncher", "Lanzaminas"), ("torpedopylon", "Torpedos"), ("flakmortar", "Mortero de metralla"),
          ("atdumbfiremissile", "Misiles AX"), ("atmulticannon", "Multicañón AX"), ("guardian_gausscannon", "Cañón Gauss guardián"),
          ("guardian_plasmalauncher", "Plasma guardián"), ("guardian_shardcannon", "Cañón de esquirlas guardián"),
          ("heatsinklauncher", "Lanzador de disipadores"), ("chafflauncher", "Lanzador de chaff"),
          ("electroniccountermeasure", "Contramedidas electrónicas"), ("plasmapointdefence", "Defensa puntual"),
          ("shieldbooster", "Potenciador de escudos"), ("cloudscanner", "Escáner de estela"),
          ("crimescanner", "Escáner de recompensas"), ("cargoscanner", "Escáner de carga"),
          ("mrascanner", "Escáner de pulsos"), ("xenoscanner", "Escáner xeno"), ("shutdownfieldneutraliser", "Neutralizador de campo")]
MOD_SORTED = sorted(MOD_ES, key=lambda x: -len(x[0]))      # el nombre mas largo primero (multicanon antes que canon)
CLS = {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}
naves = {"data": None}

def _naves():
    if naves["data"] is None:
        try:
            with open(os.path.join(HERE, "naves.json"), encoding="utf-8") as f:
                naves["data"] = json.load(f)
        except (OSError, ValueError):
            naves["data"] = {}
        naves["data"].setdefault("ships", {}); naves["data"].setdefault("fleet", {}); naves["data"].setdefault("xfer", [])
    return naves["data"]

def _naves_save():
    try:
        with open(os.path.join(HERE, "naves.json"), "w", encoding="utf-8") as f:
            json.dump(naves["data"], f, ensure_ascii=False)
    except OSError:
        pass

def mod_name(item, slot):
    it = (item or "").lower()
    name = next((es for k, es in MOD_SORTED if k in it), None) or it.replace("int_", "").replace("hpt_", "").split("_size")[0].replace("_", " ").capitalize()
    size = cls = ""
    if "_size" in it and "_class" in it:
        try:
            size = it.split("_size")[1].split("_")[0]
            cls = CLS.get(it.split("_class")[1][:1], "")
        except IndexError:
            pass
    elif it.startswith("hpt_"):
        size = {"tiny": "0", "small": "1", "medium": "2", "large": "3", "huge": "4"}.get(it.split("_")[-1], "")
        mount = "" if it.endswith("_tiny") else {"fixed": "fijo", "gimbal": "cardán", "turret": "torreta"}.get(it.split("_")[-2], "")
        if it.endswith("_tiny"):
            size = ""
        if mount:
            name += f" ({mount})"
    if "armour_grade" in it:
        size = "G" + it.split("armour_grade")[1][:1]
    return name, f"{size}{cls}"

def ship_card(e):
    mods = []
    for m in e.get("Modules") or []:
        slot = m.get("Slot") or ""
        it = (m.get("Item") or "").lower()
        if any(x in slot.lower() for x in ("paintjob", "decal", "nameplate", "shipkit", "voicepack", "weaponcolour",
                                             "enginecolour", "cockpit", "cargohatch", "planetaryapproachsuite", "bobble",
                                             "shipname", "shipid", "stringlights")) or not it or \
                it.startswith(("nameplate", "bobble", "voicepack", "decal", "paintjob", "string_lights", "weaponcustomisation",
                               "enginecustomisation")):
            continue
        nm, sz = mod_name(it, slot)
        en = m.get("Engineering") or {}
        grp = "UTILIDADES" if "tiny" in slot.lower() else \
              "ARMAS" if "hardpoint" in slot.lower() else \
              "NÚCLEO" if any(x in slot for x in ("Armour", "PowerPlant", "MainEngines", "FrameShiftDrive", "LifeSupport",
                                                   "PowerDistributor", "Radar", "FuelTank")) else "INTERNOS"
        mods.append({"g": grp, "n": nm, "s": sz, "h": round(m.get("Health", 1) * 100),
                     "e": (en.get("BlueprintName", "").replace("_", " ") + (f" G{en.get('Level')}" if en.get("Level") else "")
                           + (f" · {en.get('ExperimentalEffect_Localised')}" if en.get("ExperimentalEffect_Localised") else "")).strip(),
                     "on": m.get("On", True)})
    order = {"NÚCLEO": 0, "ARMAS": 1, "UTILIDADES": 2, "INTERNOS": 3}
    mods.sort(key=lambda x: (order.get(x["g"], 9), -int(x["s"][:1]) if (x["s"] or "")[:1].isdigit() else 0))
    items = [(m.get("Item") or "").lower() for m in e.get("Modules") or []]
    srvbay = next((i for i in items if "buggybay" in i and "largebuggybay" not in i), "")
    fbay = next((i for i in items if "fighterbay" in i), "")
    cap = {"2": 1, "4": 2, "6": 4}.get(srvbay.split("_size")[1][:1], 1) if "_size" in srvbay else 0
    return {"id": e.get("ShipID"), "type": (e.get("Ship") or "").lower(),
            "ship": e.get("Ship_Localised") or (e.get("Ship") or "").replace("_", " ").title(),
            "name": e.get("ShipName") or "", "ident": e.get("ShipIdent") or "",
            "value": (e.get("HullValue") or 0) + (e.get("ModulesValue") or 0), "jump": e.get("MaxJumpRange"),
            "fuel": ((e.get("FuelCapacity") or {}).get("Main")), "cargo": e.get("CargoCapacity"),
            "mass": e.get("UnladenMass"), "hull": round((e.get("HullHealth") or 1) * 100),
            "weapons": sum(1 for m in mods if m["g"] == "ARMAS"), "srvcap": cap, "fbay": bool(fbay),
            "mods": mods, "t": time.time()}

vehicles = {"srv": None, "srvlost": 0, "fighter": None}

def handle_v088(e):
    ev = e.get("event")
    D = _naves()
    if ev == "Loadout":
        c = ship_card(e)
        old = D["ships"].get(str(c["id"])) or {}
        D["ships"][str(c["id"])] = c
        _naves_save()
        lg = naves.get("lg") or (None, 0)
        if str(c["id"]) != str(naves.get("cur")) and naves.get("cur") is not None:
            note("shipswap", str(c["id"]))
        elif str(lg[0]) == str(c["id"]) and time.time() - lg[1] < 90:
            note("shipswap", str(c["id"]))             # ya salio en la carga: se refresca con el equipamiento
        naves["lg"] = None
        naves["cur"] = c["id"]
        vehicles.update(srv="A BORDO" if c["srvcap"] else None, srvlost=0, fighter="LISTO" if c["fbay"] else None)
        bad = [m["n"] for m in c["mods"] if m["h"] < 80]
        if bad and [m["n"] for m in old.get("mods", []) if m["h"] < 80] != bad:
            note("moddmg", f"{len(bad)}|{', '.join(bad[:4])}")
    elif ev == "StoredShips":
        here = e.get("StationName") or "", e.get("StarSystem") or ""
        fl = {}
        for x in e.get("ShipsHere") or []:
            fl[str(x.get("ShipID"))] = {"type": (x.get("ShipType") or "").lower(), "ship": x.get("ShipType_Localised") or (x.get("ShipType") or "").title(),
                                        "name": x.get("Name") or "", "sys": here[1], "st": here[0], "value": x.get("Value"),
                                        "here": True}
        for x in e.get("ShipsRemote") or []:
            fl[str(x.get("ShipID"))] = {"type": (x.get("ShipType") or "").lower(), "ship": x.get("ShipType_Localised") or (x.get("ShipType") or "").title(),
                                        "name": x.get("Name") or "", "sys": x.get("StarSystem") or "", "value": x.get("Value"),
                                        "xprice": x.get("TransferPrice"), "xtime": x.get("TransferTime"),
                                        "transit": bool(x.get("InTransit"))}
        D["fleet"] = fl; D["fleet_t"] = time.time()
        _naves_save()
    elif ev == "ShipyardTransfer":
        ts = iso2epoch(e.get("timestamp")) or time.time()
        D["xfer"] = [x for x in D["xfer"] if x.get("id") != e.get("ShipID")] + [{
            "id": e.get("ShipID"), "ship": e.get("ShipType_Localised") or (e.get("ShipType") or "").title(),
            "from": e.get("System") or "", "to": station.get("name") or "", "dist": e.get("Distance"),
            "price": e.get("TransferPrice"), "arrive": ts + (e.get("TransferTime") or 0), "done": False}]
        _naves_save()
        note("shipxfer", f"{D['xfer'][-1]['ship']}|{e.get('TransferTime') or 0}")
    elif ev == "ShipyardSwap":
        naves["swap"] = e.get("ShipID")
    elif ev in ("LaunchSRV",):
        vehicles["srv"] = "FUERA"
    elif ev == "DockSRV":
        vehicles["srv"] = "A BORDO"
    elif ev == "SRVDestroyed":
        vehicles["srvlost"] += 1; vehicles["srv"] = "PERDIDO"
    elif ev in ("RestockVehicle", "BuyVehicle"):
        vehicles.update(srvlost=0, srv="A BORDO")
    elif ev == "LaunchFighter":
        vehicles["fighter"] = "FUERA"
    elif ev == "DockFighter":
        vehicles["fighter"] = "LISTO"
    elif ev == "FighterDestroyed":
        vehicles["fighter"] = "RECONSTRUYENDO"
    elif ev == "FighterRebuilt":
        vehicles["fighter"] = "LISTO"

def xfer_check():
    if not LIVE[0]:
        return
    D = _naves()
    for x in D["xfer"]:
        if not x.get("done") and time.time() >= x.get("arrive", 0):
            x["done"] = True
            note("shiparrived", f"{x['ship']}|{x.get('to') or ''}")
            _naves_save()
    D["xfer"] = [x for x in D["xfer"] if not x.get("done") or time.time() - x.get("arrive", 0) < 3600]

def naves_pkt():
    D = _naves()
    cur = D["ships"].get(str(naves.get("cur")))
    fleet = []
    for sid, f in D["fleet"].items():
        c = D["ships"].get(sid) or {}
        fleet.append(dict(f, id=sid, jump=c.get("jump"), cargo=c.get("cargo"), weapons=c.get("weapons")))
    return {"cur": cur, "fleet": fleet[:24], "fleet_t": D.get("fleet_t"),
            "xfer": [x for x in D["xfer"] if not x.get("done")],
            "veh": {"srv": vehicles["srv"], "srvcap": (cur or {}).get("srvcap", 0), "srvlost": vehicles["srvlost"],
                    "fighter": vehicles["fighter"]}}


# ---------- v0.89: transporte, totales de carrera y nave en la carga ----------
taxi = {"st": None}
career = {"foot": None, "bonds": None, "bounties": None}

def career_add(ev, veh):
    k = "foot" if veh == "F" and ev == "FactionKillBond" else "bonds" if ev == "FactionKillBond" else \
        "bounties" if ev == "Bounty" else None
    if not k or career[k] is None:
        return ""
    career[k] += 1
    return career[k]

def handle_v089(e):
    ev = e.get("event")
    ts = iso2epoch(e.get("timestamp")) or time.time()
    if ev == "Statistics":
        c = e.get("Combat") or {}
        career.update(foot=c.get("OnFoot_Combat_Bonds"), bonds=c.get("Combat_Bonds"), bounties=c.get("Bounties_Claimed"))
    elif ev in ("BookTaxi", "BookDropship"):
        taxi.clear()
        taxi.update(st="booked", t0=ts, planet=bool(cur_st.get("Flags2", 0) & (1 << 4)),
                    kind="LANZADERA APEX" if ev == "BookTaxi" else "TRANSPORTE MILITAR",
                    sys=e.get("DestinationSystem") or "", loc=e.get("DestinationLocation") or "",
                    retreat=bool(e.get("Retreat")), cost=e.get("Cost") or 0, phase="", zone="", fac="", fstate="")
    elif (ev == "Embark" and e.get("Taxi")) or (ev == "Location" and e.get("Taxi") and taxi.get("st") != "aboard"):
        # en la retirada desde la zona de combate no hay Embark: el juego te pone dentro (Location con Taxi)
        if taxi.get("st") is None:
            taxi.update(st=None, kind="LANZADERA", sys="", loc="", retreat=False, cost=0, zone="", fac="", fstate="")
        taxi.update(st="aboard", t1=ts, phase="EMBARQUE")
    elif ev in ("Disembark", "DropshipDeploy", "CancelTaxi", "CancelDropship", "LoadGame", "Died") or \
            (ev == "Embark" and not e.get("Taxi")):
        if ev == "LoadGame" and "suit" not in str(e.get("Ship") or "").lower():
            sid = e.get("ShipID")
            if sid is not None and str(sid) != str(naves.get("cur")) and str(sid) in _naves()["ships"]:
                naves["cur"] = sid; naves["lg"] = (sid, time.time())
                note("shipswap", str(sid))             # Operations: la ficha sale ya en la pantalla de carga
        if ev in ("Disembark", "Embark") and not e.get("Taxi") and taxi.get("st") == "aboard":
            return
        if taxi.get("st") is not None:
            taxi.clear(); taxi["st"] = None
    elif taxi.get("st") == "aboard" and e.get("Taxi") is not False:
        ph = {"Undocked": "DESPEGUE", "Liftoff": "DESPEGUE", "SupercruiseEntry": "SUPERCRUCERO",
              "FSDJump": "SALTO", "SupercruiseExit": "APROXIMACIÓN", "Docked": "LLEGADA", "Touchdown": "LLEGADA"}.get(ev)
        if ph:
            taxi["phase"] = ph
        if ev == "ApproachSettlement":
            sf = e.get("StationFaction") or {}
            taxi.update(zone=e.get("Name_Localised") or e.get("Name") or "", fac=sf.get("Name") or "",
                        fstate=sf.get("FactionState") or "")

def taxi_pkt():
    if taxi.get("st") is None:
        return None
    return {k: v for k, v in taxi.items()}

def career_pkt():
    return career


# ---------- v0.92: escaneos, tipos de estacion, portanaves y mega nave ----------
v092 = {"nofire": False, "stolen": 0}
EDSM_TYPES = (("coriolis", "Coriolis"), ("orbis", "Orbis"), ("ocellus", "Ocellus"), ("dodec", "Dodec"),
              ("asteroid", "AsteroidBase"), ("planetary port", "CraterPort"), ("planetary outpost", "CraterOutpost"),
              ("mega ship", "MegaShip"), ("megaship", "MegaShip"), ("fleet carrier", "FleetCarrier"),
              ("settlement", "OnFootSettlement"), ("outpost", "Outpost"))
stmem = {"data": None}

def _stmem():
    if stmem["data"] is None:
        try:
            with open(os.path.join(HERE, "estaciones.json"), encoding="utf-8") as f:
                stmem["data"] = json.load(f)
        except (OSError, ValueError):
            stmem["data"] = {}
    return stmem["data"]

def _stmem_save():
    try:
        with open(os.path.join(HERE, "estaciones.json"), "w", encoding="utf-8") as f:
            json.dump(stmem["data"], f, ensure_ascii=False)
    except OSError:
        pass

def st_remember(name, **kv):
    if not name:
        return
    M = _stmem()
    k = name.lower()
    old = M.get(k) or {}
    new = dict(old, **{a: b for a, b in kv.items() if b is not None})
    if new != old:
        M[k] = new
        _stmem_save()

# ---------- v1.0b22: ficha de la estación al pedir atraque ----------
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

def fetch_st_types(system):
    try:
        url = "https://www.edsm.net/api-system-v1/stations?systemName=" + urllib.parse.quote(system)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ElitePanel"}), timeout=30) as r:
            data = json.loads(r.read().decode("utf-8") or "{}")
    except Exception:
        return
    for x in data.get("stations") or []:
        t = (x.get("type") or "").lower()
        typ = next((v for k, v in EDSM_TYPES if k in t), None)
        fac = (x.get("controllingFaction") or {}).get("name")
        old = _stmem().get((x.get("name") or "").lower()) or {}
        if (typ and not old.get("type")) or (fac and not old.get("fac")):
            st_remember(x.get("name"), type=old.get("type") or typ, fac=old.get("fac") or fac)
        if not old.get("services") or old.get("src") == "edsm":                               # v1.0b22
            try:
                st_remember(x.get("name"), **edsm_st_extra(x))
            except Exception:
                pass

def handle_v092(e):
    ev = e.get("event")
    if ev in ("FSSDiscoveryScan", "SAAScanComplete", "LaunchDrone", "FSSAllBodiesFound"):
        info["scan_t"] = time.time() if LIVE[0] else 0
    elif ev in ("DockingRequested", "DockingGranted", "Docked"):
        st_remember(e.get("StationName"), type=e.get("StationType"),
                    services=e.get("StationServices") if ev == "Docked" else None,
                    fac=(e.get("StationFaction") or {}).get("Name") if ev == "Docked" else None,
                    eco=e.get("StationEconomy_Localised") if ev == "Docked" else None,
                    gov=e.get("StationGovernment_Localised") if ev == "Docked" else None,
                    alle=e.get("StationAllegiance") if ev == "Docked" else None,
                    dist=e.get("DistFromStarLS") if ev == "Docked" else None,
                    src="dock" if ev == "Docked" else None)
        if ev == "Docked" and LIVE[0] and e.get("MarketID") and e.get("MarketID") != market.get("mid"):
            threading.Thread(target=fetch_market_edsm, args=(e.get("MarketID"), e.get("StationName")), daemon=True).start()
        if ev == "Docked" and ops["on"] and (e.get("StationType") == "MegaShip" or "megaship" in (e.get("StationName") or "").lower()):
            info["mega"] = iso2epoch(e.get("timestamp")) or time.time()
    elif ev == "DockingDenied":
        st_remember(e.get("StationName"), type=e.get("StationType"), denied=e.get("Reason"))
    elif ev in ("Undocked", "LoadGame", "Died") or (ev == "GameModeChange" and not ops["on"]):
        info["mega"] = None
    if ev == "Embark":
        combat["sd"] = None                               # el escudo de a pie no cuenta en la nave
    if ev == "ReceiveText":
        m = e.get("Message") or ""
        if "NoFireZone_entered" in m:
            v092["nofire"] = True
        elif "NoFireZone_exited" in m:
            v092["nofire"] = False
    elif ev in ("SupercruiseEntry", "FSDJump"):
        v092["nofire"] = False
    elif ev == "Cargo" and e.get("Vessel") == "Ship":
        v092["stolen"] = sum(x.get("Stolen", 0) for x in e.get("Inventory") or [])
    elif ev == "Scanned":
        bad = cur_st.get("LegalState") == "IllegalCargo" or v092["stolen"] > 0
        who = (target or {}).get("pilot") or ""
        note("scanned", f"{e.get('ScanType') or 'Unknown'}|{who}|{int(bad)}|{int(v092['nofire'])}")

def dst_info(st):
    D = st.get("Destination") or {}
    nm = D.get("Name_Localised") or D.get("Name") or ""
    if not nm or nm.startswith("$"):
        return None
    m = _stmem().get(nm.lower())
    return dict(m, name=nm) if m else None


# ---------- v0.93: mercado de EDSM al atracar ----------
market_prev = {}
market_edsm = {}

def fetch_market_edsm(mid, name):
    try:
        url = "https://www.edsm.net/api-system-v1/stations/market?marketId=" + str(mid)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ElitePanel"}), timeout=30) as r:
            data = json.loads(r.read().decode("utf-8") or "{}")
    except Exception as ex:
        print("EDSM mercado:", ex, flush=True)
        market_edsm.clear(); market_edsm.update(station=name, mid=mid, none=True); return
    com = data.get("commodities") or []
    if not com:
        market_edsm.clear(); market_edsm.update(station=name, mid=mid, none=True); return
    try:
        with open(os.path.join(DIR, "Cargo.json"), encoding="utf-8") as f:
            inv = {x.get("Name", "").lower(): x.get("Count", 0) for x in json.load(f).get("Inventory") or [] if not x.get("Stolen")}
    except (OSError, ValueError):
        inv = {}
    rows, best = [], []
    for c in com:
        key, nm, sell = (c.get("id") or "").lower(), (c.get("name") or "?")[:26], c.get("sellPrice") or 0
        if key in inv and sell:
            rows.append([nm, inv[key], sell, 0, c.get("demand", 0)])
        if sell and c.get("demand", 0) > 0:
            best.append([nm, sell, 0])
    rows.sort(key=lambda r: -r[1] * r[2])
    best.sort(key=lambda r: -r[1])
    market_edsm.clear()
    market_edsm.update(station=name, mid=mid, src="EDSM", t=time.time(), sell=rows[:20], best=best[:8])
    print("EDSM: mercado de", name, len(com), "productos", flush=True)


# ---------- v0.94: resumen del dia ----------
def handle_v094(e):
    if not sess:
        return
    ts = iso2epoch(e.get("timestamp")) or time.time()
    if sess.get("seg") and ts > (sess.get("lastts") or 0):
        sess["lastts"] = ts
    if e.get("event") == "Shutdown" and sess.get("seg"):
        sess["play"] = sess.get("play", 0) + max(0, ts - sess["seg"])
        sess["seg"] = None

def play_alive():
    """Con el juego abierto (Status.json al dia) el tramo de juego sigue vivo."""
    if not sess.get("seg") or not LIVE[0]:
        return
    try:
        if time.time() - os.path.getmtime(os.path.join(DIR, "Status.json")) < 60:
            sess["lastts"] = time.time()
    except OSError:
        pass

def day_check():
    if sess and sess.get("day") and sess["day"] != time.strftime("%Y%m%d"):
        playing = sess.get("seg") is not None
        new_session({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, force=True)
        if not playing:
            sess["seg"] = None


# ---------- v0.96 ----------
SENDER_VER = "v1.0b28"
v096 = {"uncl_t0": None, "pp": [], "eng": None}

def _v096_load():
    try:
        with open(os.path.join(HERE, "sin_cobrar_desde.json"), encoding="utf-8") as f:
            v096["uncl_t0"] = json.load(f).get("t0")
    except (OSError, ValueError):
        pass

def _v096_save():
    try:
        with open(os.path.join(HERE, "sin_cobrar_desde.json"), "w", encoding="utf-8") as f:
            json.dump({"t0": v096["uncl_t0"]}, f)
    except OSError:
        pass

def pp_week_start(now=None):
    """Corte semanal de Powerplay: jueves 07:00 UTC."""
    now = now or time.time()
    g = time.gmtime(now)
    days = (g.tm_wday - 3) % 7
    t = calendar.timegm((g.tm_year, g.tm_mon, g.tm_mday, 7, 0, 0)) - days * 86400
    return t if t <= now else t - 7 * 86400

def handle_v096(e):
    ev = e.get("event")
    ts = iso2epoch(e.get("timestamp")) or time.time()
    if ev in ("FactionKillBond", "Bounty"):
        if not v096["uncl_t0"]:
            v096["uncl_t0"] = ts; _v096_save()
    elif ev == "RedeemVoucher" or (ev == "Resurrect" and (e.get("Option") or "").lower() == "rebuy"):
        n, c = ledger_tot()
        if not c and v096["uncl_t0"]:
            v096["uncl_t0"] = None; _v096_save()
    elif ev == "MiningRefined":
        if sum((mining.get("refined") or {}).values()) <= 1 or not mining.get("t0"):
            mining["t0"] = ts
        mining["t1"] = ts
    elif ev == "PowerplayMerits":
        v096["pp"].append((ts, e.get("MeritsGained") or 0))
        v096["pp"] = [x for x in v096["pp"] if x[0] >= pp_week_start() - 86400]
    elif ev == "Docked":
        v096["eng"] = e.get("StationName") if "engineer" in [x.lower() for x in e.get("StationServices") or []] else None
        if v096["eng"]:
            note("engbase", v096["eng"])
    elif ev == "Undocked":
        v096["eng"] = None
    if ev == "EngineerProgress":
        for x in (e.get("Engineers") or [e]):
            if x.get("Engineer"):
                engprog[x["Engineer"].lower()] = [x.get("Progress") or "", x.get("Rank")]

engprog = {}

def v096_pkt():
    w0 = pp_week_start()
    avg = (sum(fuel_used) / len(fuel_used)) if fuel_used else None
    return {"sver": SENDER_VER, "uncl_t0": v096["uncl_t0"], "fuelj": avg,
            "ppweek": {"merits": sum(m for t, m in v096["pp"] if t >= w0), "end": w0 + 7 * 86400},
            "engbase": v096["eng"], "engprog": engprog}


# ---------- v1.0 beta 3 ----------
# --- recorrido (mapa de VIAJES) ---
VJ_FILE = os.path.join(HERE, "viajes.json")
VJ = {"pts": {}, "files": set(), "dirty": True, "pkt": None, "built": 0, "saved": 0, "lock": threading.Lock()}

def vj_load():
    try:
        with open(VJ_FILE, encoding="utf-8") as f:
            j = json.load(f)
        VJ["pts"] = {p[0]: p for p in j.get("pts") or []}
        VJ["files"] = set(j.get("files") or [])
    except Exception:
        pass

def vj_save(force=False):
    if not force and time.time() - VJ["saved"] < 60:
        return
    VJ["saved"] = time.time()
    try:
        with VJ["lock"]:
            data = {"pts": sorted(VJ["pts"].values()), "files": sorted(VJ["files"])}
        with open(VJ_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        os.replace(VJ_FILE + ".tmp", VJ_FILE)
    except OSError as ex:
        print("viajes.json:", ex, flush=True)

def vj_event(e):
    ev = e.get("event")
    if ev in ("FSDJump", "CarrierJump", "Location") and e.get("StarPos") and e.get("timestamp"):
        x, y, z = e["StarPos"]
        with VJ["lock"]:
            VJ["pts"][e["timestamp"]] = [e["timestamp"], e.get("StarSystem") or "?", round(x, 2), round(y, 2), round(z, 2),
                                         1 if e.get("Docked") else 0]
        VJ["dirty"] = True
    elif ev == "Docked" and e.get("timestamp"):
        with VJ["lock"]:
            prev = [k for k in VJ["pts"] if k <= e["timestamp"]]
            if prev:
                p = VJ["pts"][max(prev)]
                if p[1] == e.get("StarSystem"):
                    p[5] = 1
        VJ["dirty"] = True

def vj_scan_all():
    """Una sola vez: recorre todos los journals que no se habian leido (solo saltos y atraques)."""
    files = sorted(glob.glob(os.path.join(DIR, "Journal.*.log")))
    newest = files[-1] if files else None
    n0 = len(VJ["pts"])
    for f in files:
        b = os.path.basename(f)
        if b in VJ["files"]:
            continue
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if '"StarPos"' in line or '"event":"Docked"' in line:
                        try:
                            vj_event(json.loads(line))
                        except ValueError:
                            pass
        except OSError:
            continue
        if f != newest:
            VJ["files"].add(b)
    vj_save(True)
    print(f"Viajes: {len(VJ['pts'])} puntos (+{len(VJ['pts']) - n0} de journals antiguos)", flush=True)

def _rdp(pts, eps):
    if len(pts) < 3:
        return list(range(len(pts)))
    (x1, z1), (x2, z2) = pts[0], pts[-1]
    L = math.hypot(x2 - x1, z2 - z1) or 1e-9
    dmax, k = -1, 0
    for i in range(1, len(pts) - 1):
        d_ = abs((x2 - x1) * (z1 - pts[i][1]) - (x1 - pts[i][0]) * (z2 - z1)) / L
        if d_ > dmax:
            dmax, k = d_, i
    if dmax <= eps:
        return [0, len(pts) - 1]
    a = _rdp(pts[:k + 1], eps)
    b = _rdp(pts[k:], eps)
    return a + [i + k for i in b[1:]]

def vj_period(pts, cap=200):
    seq = []
    for p in pts:
        if not seq or seq[-1][1] != p[1]:
            seq.append(list(p))
        elif p[5]:
            seq[-1][5] = 1
    if not seq:
        return None
    pos = {p[1]: (p[2], p[4]) for p in seq}
    visits, dock = {}, set()
    for p in seq:
        visits[p[1]] = visits.get(p[1], 0) + 1
        if p[5]:
            dock.add(p[1])
    ly = sum(math.dist(a[2:5], b[2:5]) for a, b in zip(seq, seq[1:]))
    xs = [p[2] for p in seq]; zs = [p[4] for p in seq]
    ext = max(max(xs) - min(xs), max(zs) - min(zs), 1)
    anchor = [i for i, p in enumerate(seq) if i in (0, len(seq) - 1) or visits[p[1]] >= 2 or p[1] in dock]
    eps = max(5.0, ext * 0.01)
    while True:
        keep = []
        for a, b in zip(anchor, anchor[1:]):
            run = [(seq[i][2], seq[i][4]) for i in range(a, b + 1)]
            ks = _rdp(run, eps)
            keep += [a + i for i in ks[:-1]]
        keep.append(anchor[-1])
        keep = sorted(set(keep))
        if len({seq[i][1] for i in keep}) <= cap or eps > ext:
            break
        eps *= 2
    idx, nodes, edges = {}, [], {}
    for i in keep:
        nm = seq[i][1]
        if nm not in idx:
            idx[nm] = len(nodes)
            nodes.append([nm, round(pos[nm][0], 1), round(pos[nm][1], 1), visits[nm], 1 if nm in dock else 0])
    for a, b in zip(keep, keep[1:]):
        i, j = idx[seq[a][1]], idx[seq[b][1]]
        if i == j:
            continue
        k_ = (min(i, j), max(i, j))
        c, h = edges.get(k_, (0, 0))
        edges[k_] = (c + 1, max(h, b - a))
    for n in nodes:                                   # nombres solo de los sitios que importan
        if n[3] < 2 and not n[4] and n[0] != seq[-1][1]:
            n[0] = ""
    return {"n": nodes, "e": [[i, j, c, h] for (i, j), (c, h) in edges.items()],
            "j": len(seq) - 1, "ly": round(ly), "s": len(visits), "cur": seq[-1][1]}

def vj_pkt():
    if VJ["pkt"] is not None and (not VJ["dirty"] or time.time() - VJ["built"] < 30):
        return VJ["pkt"]
    with VJ["lock"]:
        pts = sorted(VJ["pts"].values())
    now = time.time()
    out = {}
    for k, days in (("7", 7), ("30", 30), ("90", 90), ("all", None)):
        sel = pts if days is None else [p for p in pts if (iso2epoch(p[0]) or 0) >= now - days * 86400]
        try:
            out[k] = vj_period(sel)
        except Exception as ex:
            print("viajes:", ex, flush=True); out[k] = None
    VJ.update(pkt=out, built=now, dirty=False)
    if LIVE[0]:
        vj_save()
    return out

vj_load()
threading.Thread(target=vj_scan_all, daemon=True).start()

# --- BGS: tick (tick.edcd.io) y cambios desde tu ultima visita ---
BGS_FILE = os.path.join(HERE, "bgs_visto.json")
try:
    with open(BGS_FILE, encoding="utf-8") as _f:
        BGSMEM = json.load(_f)
except Exception:
    BGSMEM = {}
_bgs_saved = [0.0]

def tick_loop():
    while True:
        try:
            req = urllib.request.Request("https://tick.edcd.io/api/tick", headers={"User-Agent": "PanelEliteRPi/1.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                t = json.loads(r.read().decode())
            info["tick"] = calendar.timegm(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S"))
        except Exception as ex:
            print("Tick BGS:", ex, flush=True)
        time.sleep(600)

threading.Thread(target=tick_loop, daemon=True).start()

def handle_v100b3(e):
    ev = e.get("event")
    vj_event(e)
    if ev in ("LoadGame", "Died"):
        fighter["state"] = "hangar"
    if ev in ("FSDJump", "Location", "CarrierJump") and e.get("SystemAddress"):
        ETK["want"] = (e["SystemAddress"], e.get("StarSystem"))
        facs = e.get("Factions") or []
        if not facs:
            info["bgsv"] = None
            return
        k = str(e["SystemAddress"])
        infl = {f.get("Name"): round(f.get("Influence") or 0, 4) for f in facs}
        prev = BGSMEM.get(k)
        t = iso2epoch(e.get("timestamp")) or time.time()
        info["bgsv"] = {"sys": e.get("StarSystem"), "prev": prev["t"] if prev else None,
                        "chg": (prev["i"] != infl) if prev else None}
        BGSMEM[k] = {"t": t, "i": infl}
        if LIVE[0] and time.time() - _bgs_saved[0] > 60:
            _bgs_saved[0] = time.time()
            try:
                with open(BGS_FILE, "w", encoding="utf-8") as f:
                    json.dump(BGSMEM, f, separators=(",", ":"))
            except OSError:
                pass


# --- tick del BGS de cada sistema (EDCAS) ---
ETK = {"want": None, "have": None, "t": 0}
EDCAS_API = "https://edservertick.de/api/v1/systems/{}/"

def _iso(s):
    from datetime import datetime
    try:
        return datetime.fromisoformat((s or "").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None

def _edcas(addr, what):
    req = urllib.request.Request(EDCAS_API.format(addr) + what, headers={"User-Agent": "PanelEliteRPi/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode() or "null")

def etick_loop():
    while True:
        time.sleep(5)
        w = ETK["want"]
        if not w or not LIVE[0]:
            continue
        if w == ETK["have"] and time.time() - ETK["t"] < 600:
            continue                                    # como mucho una vez cada 10 min por sistema
        ETK.update(have=w, t=time.time())
        addr, name = w
        try:
            p = _edcas(addr, "tick-prediction")
            hist = []
            try:
                for t in (_edcas(addr, "ticks") or [])[-12:]:
                    lo, hi = _iso(t.get("tick_lower")), _iso(t.get("tick_upper"))
                    if lo and hi:
                        hist.append(round((lo + hi) / 2))
            except Exception:
                pass
            info["etick"] = {"sys": name, "next": _iso((p or {}).get("next_tick")), "win": (p or {}).get("window_minutes") or 0,
                             "last": _iso((p or {}).get("last_tick")), "hist": sorted(hist), "t": time.time()} if p else \
                            {"sys": name, "none": True, "hist": sorted(hist), "t": time.time()}
        except Exception as ex:
            print("EDCAS:", ex, flush=True)

threading.Thread(target=etick_loop, daemon=True).start()


# --- boton IR del panel: copia el nombre del sistema al portapapeles ---
def clip_copy(txt):
    import os as _os, subprocess as _sp
    txt = "".join(c for c in txt if c.isprintable())
    try:
        if _os.name == "nt":
            _sp.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Set-Clipboard -Value $env:EP_CLIP"],
                    env={**_os.environ, "EP_CLIP": txt}, creationflags=0x08000000, timeout=15)
        else:
            _sp.run(["xclip", "-selection", "clipboard"], input=txt.encode(), timeout=10)
        print("Copiado al portapapeles:", txt, flush=True)
    except Exception as e:
        print("No pude copiar al portapapeles:", e, flush=True)


# --- paquetes grandes: se parten (lo basico y cada dato pesado por separado) ---
_split_warn = set()

def send_split(out):
    core = {k: v for k, v in out.items() if k not in HEAVY}
    parts = [core] + [{k: out[k]} for k in HEAVY if k in out]
    for p in parts:
        data = b"Z" + zlib.compress(json.dumps(p).encode(), 6)
        if len(data) < 60000:
            manda(data)
        elif "viajes" in p and isinstance(p["viajes"], dict):
            vj = dict(p["viajes"])                       # VIAJES enorme: quita primero TODO y luego 3 MESES
            for per in sorted(vj, key=lambda x: {"all": 0, "todo": 0, "90": 1}.get(str(x), 9)):
                vj.pop(per, None)
                data = b"Z" + zlib.compress(json.dumps({"viajes": vj}).encode(), 6)
                if len(data) < 60000:
                    manda(data)
                    if "vj_cut" not in _split_warn:
                        _split_warn.add("vj_cut"); print("AVISO: VIAJES muy grande, sin el periodo", per, flush=True)
                    break
        else:
            k = next(iter(p)) if len(p) == 1 else "basico"
            if k not in _split_warn:
                _split_warn.add(k)
                print(f"AVISO: '{k}' no cabe ni solo ({len(data)} bytes comprimido); no se envía", flush=True)


# --- colonizacion: construcciones (ColonisationConstructionDepot) ---
COL_FILE = os.path.join(HERE, "colonia.json")
COL = {"dep": {}, "dock": None, "docked": {}, "isdep": False, "depmid": None}
COL_DEPOT_WORDS = ("construction", "colonisation", "colonization")

def col_key(n):
    return (n or "").lower().strip("$").replace("_name;", "")

def col_load():
    try:
        with open(COL_FILE, encoding="utf-8") as f:
            COL["dep"] = json.load(f) or {}
    except (OSError, ValueError):
        pass

def col_save():
    try:
        with open(COL_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(COL["dep"], f, ensure_ascii=False)
        os.replace(COL_FILE + ".tmp", COL_FILE)
    except OSError as ex:
        print("colonia.json:", ex, flush=True)

def col_need():
    """{mercancia: lo que falta} de la construccion activa (la ultima que has visitado sin terminar)."""
    act = col_active()
    if not act:
        return {}
    return {k: r[1] - r[2] for k, r in act.get("res", {}).items() if r[1] - r[2] > 0}

def col_active():
    L = [d for d in COL["dep"].values() if not d.get("done") and not d.get("fail")]
    return max(L, key=lambda d: d.get("t", 0)) if L else None

def col_event(e):
    ev = e.get("event")
    if ev == "Docked":
        COL["dock"] = str(e.get("MarketID"))
        COL["docked"] = {"sys": e.get("StarSystem"), "st": e.get("StationName_Localised") or e.get("StationName"),
                         "type": e.get("StationType")}
        txt = ((e.get("StationType") or "") + " " + (e.get("StationName") or "")).lower()
        COL["isdep"] = any(w in txt for w in COL_DEPOT_WORDS)
        COL["depmid"] = None
        if COL["isdep"]:
            print(time.strftime("%H:%M:%S"), "Colonia: atracado en depósito", COL["docked"]["st"], "·", e.get("StationType"),
                  "· mercado", COL["dock"], flush=True)
    elif ev == "Undocked":
        COL["dock"] = None; COL["isdep"] = False; COL["depmid"] = None
    elif ev == "DockingGranted":
        colbuy_check(e)
    if ev == "Docked" and str(e.get("MarketID") or "") != str(COLBUY.get("mid") or ""):
        colbuy_check(e)
    elif ev in ("FSDJump", "Location", "CarrierJump") and e.get("StarSystem"):
        CSYS["cur"] = e["StarSystem"]
        colsys_want(e)
    elif ev == "ColonisationConstructionDepot":
        mid = str(e.get("MarketID"))
        d = COL["dep"].setdefault(mid, {"mid": mid})
        if COL["dock"] and (COL["isdep"] or COL["dock"] == mid):
            COL["depmid"] = mid
        print(time.strftime("%H:%M:%S"), "Colonia: datos del depósito", mid, f"{(e.get('ConstructionProgress') or 0) * 100:.1f} %",
              "(atracado aquí)" if COL["depmid"] == mid else "", flush=True)
        if (COL["dock"] == mid or COL["depmid"] == mid) and COL["docked"]:
            d["sys"], d["st"] = COL["docked"].get("sys"), COL["docked"].get("st")
        d.update(t=iso2epoch(e.get("timestamp")) or time.time(), prog=round((e.get("ConstructionProgress") or 0) * 100, 1),
                 done=bool(e.get("ConstructionComplete")), fail=bool(e.get("ConstructionFailed")))
        d["res"] = {col_key(r.get("Name")): [(r.get("Name_Localised") or col_key(r.get("Name")))[:26],
                                             r.get("RequiredAmount", 0), r.get("ProvidedAmount", 0)]
                    for r in e.get("ResourcesRequired") or []}
        for k in sorted(COL["dep"], key=lambda k: COL["dep"][k].get("t", 0))[:-6]:   # las 6 ultimas
            COL["dep"].pop(k, None)
        col_save()
        try:
            colsys_want(e)
        except Exception:
            pass
        try:
            load_market()
        except Exception:
            pass
    elif ev == "ColonisationContribution":
        d = COL["dep"].get(str(e.get("MarketID")))
        if d:
            for c in e.get("Contributions") or []:
                r = d.get("res", {}).get(col_key(c.get("Name")))
                if r:
                    r[2] = min(r[1], r[2] + (c.get("Amount") or 0))
            col_save()

def col_pkt():
    L = sorted(COL["dep"].values(), key=lambda d: -d.get("t", 0))
    out = []
    for d in L[:4]:
        res = sorted(([r[0], r[1], r[2], k] for k, r in (d.get("res") or {}).items()), key=lambda r: -(r[1] - r[2]))
        out.append({"mid": d["mid"], "sys": d.get("sys") or "", "st": d.get("st") or "", "t": d.get("t", 0),
                    "prog": d.get("prog", 0), "done": d.get("done"), "fail": d.get("fail"), "res": res})
    dk = COL["dock"] if COL["dock"] in COL["dep"] else COL["depmid"] or ("d" + COL["dock"] if COL["dock"] and COL["isdep"] else None)
    return {"list": out, "dock": dk}

_handle_market_b7 = handle_market

def handle_market(e):
    _handle_market_b7(e)
    try:
        col_event(e)
    except Exception as ex:
        print("colonia:", ex, flush=True)

col_load()

# --- colonizacion: donde se vende en el sistema lo que falta (EDSM) ---
CSYS = {"cur": None, "sys": None, "t": 0, "status": "", "n": 0, "off": {}, "busy": False, "mk": {}}
COLBUY = {}

def colsys_want(e=None):
    """Lanza la consulta si hay construccion sin terminar, el evento es de ahora y no esta ya hecha (30 min)."""
    if e is not None and time.time() - (iso2epoch(e.get("timestamp")) or 0) > 600:
        return                                          # journals antiguos al arrancar: nada
    sysn = CSYS["cur"]
    if not sysn or not col_active() or CSYS["busy"]:
        return
    if CSYS["sys"] == sysn and time.time() - CSYS["t"] < 1800:
        return
    CSYS.update(busy=True, sys=sysn, status="consultando EDSM…", off={}, n=0, t=time.time())
    threading.Thread(target=colsys_fetch, args=(sysn,), daemon=True).start()

def _edsm_get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ElitePanel"}), timeout=30) as r:
        return json.loads(r.read().decode("utf-8") or "{}")

def colsys_fetch(sysn):
    import urllib.parse
    try:
        j = _edsm_get("https://www.edsm.net/api-system-v1/stations?" + urllib.parse.urlencode({"systemName": sysn}))
        sts = [x for x in (j.get("stations") or []) if x.get("haveMarket") and x.get("marketId")]
        sts.sort(key=lambda x: x.get("distanceToArrival") or 9e9)
        off, n, mk = {}, 0, {}
        for st in sts[:15]:
            time.sleep(1)                               # sin prisa: EDSM pide no saturar
            try:
                m = _edsm_get("https://www.edsm.net/api-system-v1/stations/market?marketId=" + str(st["marketId"]))
            except Exception as ex:
                print("EDSM mercado", st.get("name"), ex, flush=True); continue
            n += 1
            typ = st.get("type") or ""
            pad = "M" if "Outpost" in typ else "?" if "Settlement" in typ else "L"
            mt = iso2epoch(((st.get("updateTime") or {}).get("market") or "").replace(" ", "T") + "Z") or 0
            mk[str(st["marketId"])] = {(c.get("id") or "").lower(): [c["stock"], c.get("buyPrice") or 0]
                                       for c in m.get("commodities") or [] if (c.get("stock") or 0) > 0}
            CSYS.setdefault("mkt", {})[str(st["marketId"])] = iso2epoch(((st.get("updateTime") or {}).get("market") or "").replace(" ", "T") + "Z") or 0
            for c in m.get("commodities") or []:
                if (c.get("stock") or 0) > 0:
                    off.setdefault((c.get("id") or "").lower(), []).append(
                        [(st.get("name") or "?")[:30], c["stock"], c.get("buyPrice") or 0, round(st.get("distanceToArrival") or 0),
                         pad, mt, "Fleet Carrier" in typ or "Drake" in typ, str(st["marketId"])])
        for k in off:
            off[k].sort(key=lambda r: (-r[1], r[3]))
            off[k] = off[k][:3]
        if CSYS["sys"] == sysn:
            CSYS.update(off=off, n=n, mk=mk, t=time.time(), status="ok" if n else "sin datos en EDSM")
        print(time.strftime("%H:%M:%S"), f"Colonia: {sysn}: {n} mercados en EDSM, {len(off)} mercancías", flush=True)
    except Exception as ex:
        CSYS.update(status="error EDSM", t=time.time())
        print("Colonia EDSM:", ex, flush=True)
    finally:
        CSYS["busy"] = False

def colsys_pkt():
    need = col_need()
    if not CSYS["sys"]:
        return {}
    return {"sys": CSYS["sys"], "t": CSYS["t"], "status": CSYS["status"], "n": CSYS["n"],
            "off": {k: v for k, v in CSYS["off"].items() if k in need}}


# --- colonizacion: que vende la estacion a la que vas (al conceder el atraque) ---
def colbuy_check(e):
    if time.time() - (iso2epoch(e.get("timestamp")) or 0) > 600 or not col_active():
        return
    mid = str(e.get("MarketID") or "")
    name = e.get("StationName_Localised") or e.get("StationName") or "?"
    txt = ((e.get("StationType") or "") + " " + (e.get("StationName") or "")).lower()
    dep = any(w in txt for w in COL_DEPOT_WORDS) or mid in COL["dep"]
    base = {"t": time.time(), "st": name, "mid": mid, "dep": dep}
    if dep:
        COLBUY.clear(); COLBUY.update(base, status="deposito", keys=[]); return
    if CSYS.get("sys") == CSYS.get("cur") and mid in (CSYS.get("mk") or {}):
        COLBUY.clear(); COLBUY.update(base, status="ok", keys=list(CSYS["mk"][mid]), items=CSYS["mk"][mid], src="EDSM",
                                      mt=(CSYS.get("mkt") or {}).get(mid, 0)); return
    def run():
        try:
            m = _edsm_get("https://www.edsm.net/api-system-v1/stations/market?marketId=" + mid)
            com = m.get("commodities") or []
            res = dict(base, status="ok" if com else "sin datos",
                       keys=[(c.get("id") or "").lower() for c in com if (c.get("stock") or 0) > 0], src="EDSM",
                       items={(c.get("id") or "").lower(): [c["stock"], c.get("buyPrice") or 0] for c in com if (c.get("stock") or 0) > 0})
        except Exception as ex:
            res = dict(base, status="error", keys=[])
            print("Colonia EDSM estación:", ex, flush=True)
        res["t"] = time.time()
        COLBUY.clear(); COLBUY.update(res)
        print(time.strftime("%H:%M:%S"), f"Colonia: {name}: {res['status']}, {len(res['keys'])} mercancías a la venta (EDSM)", flush=True)
    threading.Thread(target=run, daemon=True).start()


# --- despegue dentro de una estacion con hangar y salida por la ranura ---
HANGAR = ("coriolis", "orbis", "ocellus", "bernal", "asteroid", "dodec")
info["exitst"] = None

def exit_event(e):
    ev = e.get("event")
    x = info.get("exitst")
    if ev == "Undocked":
        if any(h in (e.get("StationType") or "").lower() for h in HANGAR) and not e.get("Taxi"):
            info["exitst"] = {"t0": iso2epoch(e.get("timestamp")) or time.time(), "st": e.get("StationName_Localised") or e.get("StationName"),
                              "type": e.get("StationType"), "out": None}
        return
    if not x or x.get("out"):
        return
    t = iso2epoch(e.get("timestamp")) or time.time()
    why = None
    if ev == "Music" and t - x["t0"] > 5 and e.get("MusicTrack") not in ("Starport", "DockingComputer", "GalaxyMap", "SystemMap", "MainMenu", "CQCMenu"):
        why = "música " + str(e.get("MusicTrack"))
    elif ev in ("SupercruiseEntry", "StartJump", "FSDJump", "Docked", "Died", "Shutdown"):
        why = ev
    elif t - x["t0"] > 420:
        why = "tiempo"
    if why:
        x["out"] = t; x["why"] = why
        if LIVE[0]:
            print(time.strftime("%H:%M:%S"), "Salida de la estación:", why, flush=True)

_handle_market_b11 = handle_market

def handle_market(e):
    _handle_market_b11(e)
    try:
        exit_event(e)
    except Exception as ex:
        print("salida:", ex, flush=True)


# --- nombres de faccion para comparar recompensas ---
def _fnorm(x):
    x = (x or "").lower().strip()
    if x.startswith("$faction_"):
        x = x[9:]
    return x.rstrip(";").strip()

def _fmatch(k, f):
    a, b = _fnorm(k), _fnorm(f)
    return bool(a and b) and (a == b or a.startswith(b[:20]) or b.startswith(a[:20]))


# ---------- v1.0 beta 13: bodega por nombre interno, pasajeros y ventas ----------
cargok = {}                                              # nombre interno -> toneladas
pax = {}                                                 # MissionID -> datos de la mision de pasajeros
PAXS = {"day": None, "n": 0, "cr": 0}                    # pasajeros entregados hoy y sus creditos

def pax_event(e):
    ev = e.get("event")
    if ev == "MissionAccepted" and e.get("PassengerCount"):
        pax[e["MissionID"]] = {"n": e.get("PassengerCount", 0), "tipo": e.get("PassengerType") or "",
                               "nom": (e.get("LocalisedName") or "")[:60], "vip": bool(e.get("PassengerVIPs")),
                               "wanted": bool(e.get("PassengerWanted")), "sys": e.get("DestinationSystem") or "",
                               "st": e.get("DestinationStation") or "", "exp": iso2epoch(e.get("Expiry")),
                               "cr": e.get("Reward", 0), "fac": e.get("Faction") or "", "t": iso2epoch(e.get("timestamp"))}
        if LIVE[0]:
            n_ = sum(p["n"] for p in pax.values())
            note("paxin", f"{e.get('PassengerCount', 0)}|{e.get('PassengerType') or ''}|{n_}|{e.get('DestinationStation') or ''}")
    elif ev == "MissionRedirected" and e.get("MissionID") in pax:
        pax[e["MissionID"]].update(sys=e.get("NewDestinationSystem") or pax[e["MissionID"]]["sys"],
                                   st=e.get("NewDestinationStation") or pax[e["MissionID"]]["st"])
    elif ev in ("MissionCompleted", "MissionAbandoned", "MissionFailed"):
        p = pax.pop(e.get("MissionID"), None)
        if p and ev == "MissionCompleted":
            day = (e.get("timestamp") or "")[:10]
            if PAXS["day"] != day:
                PAXS.update(day=day, n=0, cr=0)
            PAXS["n"] += p["n"]; PAXS["cr"] += e.get("Reward", 0)
    elif ev == "Missions":
        act = {m.get("MissionID") for m in e.get("Active") or []}
        for mid in [k for k in pax if k not in act]:
            pax.pop(mid, None)
    elif ev == "MarketSell" and LIVE[0]:
        n_, tot_ = e.get("Count", 0), e.get("TotalSale", 0)
        note("venta", f"{n_}|{(e.get('Type_Localised') or e.get('Type') or '').replace('|', ' ')}|{tot_}|"
                      f"{tot_ - (e.get('AvgPricePaid') or 0) * n_}|{e.get('AvgPricePaid') or 0}")   # v1.0b20
        note("mktsell", f"{(e.get('Type') or '').lower()}|{e.get('Type_Localised') or e.get('Type') or ''}|{e.get('Count', 0)}|{e.get('MarketID')}")

def pax_pkt():
    now = time.time()
    L = sorted(([mid, p] for mid, p in pax.items() if not p["exp"] or p["exp"] > now), key=lambda x: x[1]["exp"] or 9e12)
    return {"list": [dict(p, id=mid) for mid, p in L[:12]], "hoy": PAXS}

_handle_b13 = handle

def handle(e):
    _handle_b13(e)
    try:
        pax_event(e)
    except Exception as ex:
        print("pasajeros:", ex, flush=True)


# ---------- v1.0 beta 14b: parada de emergencia ----------
# Estrella: salida de supercrucero en la estrella sin destino elegido.
# Planeta: salida sin destino ni asentamiento cerca y, en el mismo instante, el juego vuelve a escribir
#          ApproachBody del mismo planeta (asi pasa en las paradas de emergencia; en las bajadas normales no).
EMERG = {"drop": 0.0, "settl": 0.0, "pend": None}

def emerg_event(e):
    ev = e.get("event")
    t = iso2epoch(e.get("timestamp")) or time.time()
    if ev == "SupercruiseDestinationDrop":
        EMERG["drop"] = t
    elif ev == "ApproachSettlement":
        EMERG["settl"] = t
    elif ev == "ApproachBody":
        p = EMERG["pend"]
        EMERG["pend"] = None
        if p and p[1] == e.get("Body") and 0 <= t - p[0] <= 3:
            emerg_aviso("Planet", p[1])
    elif ev == "SupercruiseExit" and not e.get("Taxi") and not e.get("Multicrew"):
        EMERG["pend"] = None
        bt = e.get("BodyType") or ""
        if t - EMERG["drop"] < 15:                       # habias elegido destino: salida normal
            return
        if bt == "Star":
            emerg_aviso(bt, e.get("Body"))
        elif bt == "Planet" and t - EMERG["settl"] > 60:
            EMERG["pend"] = (t, e.get("Body"))           # se confirma si vuelve a llegar ApproachBody
    elif ev not in ("Music", "ShipLocker", "FSSSignalDiscovered", "ReceiveText"):
        EMERG["pend"] = None

def emerg_aviso(bt, body):
    print(time.strftime("%H:%M:%S"), "PARADA DE EMERGENCIA:", body, flush=True)
    if LIVE[0]:
        note("emergstop", f"{bt}|{body or ''}")

_handle_b14 = handle

def handle(e):
    _handle_b14(e)
    try:
        emerg_event(e)
    except Exception as ex:
        print("parada de emergencia:", ex, flush=True)


# ---------- v1.0 beta 15: cuerpo actual, módulos y mercado completos, ruta externa, células de escudo ----------
CUERPOS = {}                                             # nombre -> tipo, atmósfera, vulcanismo, señales
OUTFIT, MKTALL = {}, {}
SCB = {"n": None, "max": 0, "tlo": 0, "tref": 0}
RUTAEXT = {"f": None, "m": 0, "p": [], "t": 0.0}
RUTA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rutas")

def cuerpo_event(e):
    ev = e.get("event")
    if ev == "Scan" and e.get("BodyName") and e.get("PlanetClass"):
        c = CUERPOS.setdefault(e["BodyName"], {})
        c.update(cls=e.get("PlanetClass") or "", atm=e.get("Atmosphere") or "", atmt=e.get("AtmosphereType") or "",
                 volc=e.get("Volcanism") or "", land=bool(e.get("Landable")), grav=e.get("SurfaceGravity"),
                 temp=e.get("SurfaceTemperature"))
    elif ev in ("FSSBodySignals", "SAASignalsFound") and e.get("BodyName"):
        c = CUERPOS.setdefault(e["BodyName"], {})
        for x in e.get("Signals") or []:
            ty = x.get("Type") or ""
            if "Biological" in ty:
                c["bio"] = x.get("Count", 0)
            elif "Geological" in ty:
                c["geo"] = x.get("Count", 0)
    elif ev == "FSDJump":
        CUERPOS.clear()
    elif ev == "Outfitting":
        try:
            with open(os.path.join(DIR, "Outfitting.json"), encoding="utf-8") as f:
                o = json.load(f)
            OUTFIT.clear()
            OUTFIT.update(mid=o.get("MarketID"), st=o.get("StationName"), sys=o.get("StarSystem"),
                          t=iso2epoch(o.get("timestamp")) or time.time(),
                          items=sorted({(x.get("Name") or "").lower() for x in o.get("Items") or [] if x.get("Name")}))
        except (OSError, ValueError):
            pass
    elif ev == "Market":
        try:
            with open(os.path.join(DIR, "Market.json"), encoding="utf-8") as f:
                m = json.load(f)
            items = []
            for it in m.get("Items") or []:
                k = (it.get("Name") or "").lower().strip("$").replace("_name;", "")
                items.append([k, (it.get("Name_Localised") or k)[:26], it.get("BuyPrice", 0), it.get("SellPrice", 0),
                              it.get("MeanPrice", 0), it.get("Stock", 0), it.get("Demand", 0)])
            MKTALL.clear()
            MKTALL.update(mid=m.get("MarketID"), st=m.get("StationName"), sys=m.get("StarSystem"),
                          t=iso2epoch(m.get("timestamp")) or time.time(), items=items)
        except (OSError, ValueError):
            pass
    elif ev == "Loadout":
        n = 0; hay = False
        for md in e.get("Modules") or []:
            if "shieldcellbank" in (md.get("Item") or "").lower():
                hay = True
                n += (md.get("AmmoInClip") or 0) + (md.get("AmmoInHopper") or 0)
        SCB.update(n=n if hay else None, max=max(SCB["max"], n) if hay else 0,
                   tlo=iso2epoch(e.get("timestamp")) or time.time())
    elif ev == "BuyAmmo":
        SCB["tref"] = iso2epoch(e.get("timestamp")) or time.time()

def cuerpo_pkt(st):
    b = st.get("BodyName")
    if not b:
        return None
    return dict(CUERPOS.get(b) or {}, name=b)

def rutaext_pkt():
    """El CSV más nuevo de rutas/ (se mira cada 5 s): [nombre, neutrón, saltos] de cada parada."""
    now = time.time()
    if now - RUTAEXT["t"] < 5:
        return RUTAEXT.get("pkt")
    RUTAEXT["t"] = now
    try:
        fs = [os.path.join(RUTA_DIR, f) for f in os.listdir(RUTA_DIR) if f.lower().endswith(".csv")]
    except OSError:
        fs = []
    if not fs:
        RUTAEXT.update(f=None, p=[], pkt=None)
        return None
    f = max(fs, key=os.path.getmtime)
    m = os.path.getmtime(f)
    if f != RUTAEXT["f"] or m != RUTAEXT["m"]:
        import csv as _csv
        paradas = []
        try:
            with open(f, encoding="utf-8-sig", newline="") as fh:
                filas = list(_csv.reader(fh))
            cab = [c.strip().lower() for c in (filas[0] if filas else [])]
            ci = next((i for i, c in enumerate(cab) if "system" in c or "sistema" in c), 0)
            ni = next((i for i, c in enumerate(cab) if "neutron" in c or "neutrón" in c), None)
            ji = next((i for i, c in enumerate(cab) if c in ("jumps", "saltos")), None)
            for r in filas[1:501]:
                if len(r) > ci and r[ci].strip():
                    neu = ni is not None and len(r) > ni and r[ni].strip().lower() in ("yes", "true", "1", "si", "sí")
                    paradas.append([r[ci].strip(), neu, r[ji].strip() if ji is not None and len(r) > ji else ""])
            print(time.strftime("%H:%M:%S"), "RUTA EXTERNA:", os.path.basename(f), len(paradas), "paradas", flush=True)
        except Exception as ex:
            print("ruta externa:", ex, flush=True)
        RUTAEXT.update(f=f, m=m, p=paradas)
    RUTAEXT["pkt"] = {"f": os.path.basename(RUTAEXT["f"]), "m": RUTAEXT["m"], "p": RUTAEXT["p"]}
    return RUTAEXT["pkt"]

_handle_b15 = handle

def handle(e):
    _handle_b15(e)
    try:
        cuerpo_event(e)
    except Exception as ex:
        print("cuerpo/outfitting:", ex, flush=True)

# ---- v1.0b17: misiones de masacre y evacuaciones ----
MASS = {}                                                   # MissionID -> misión de masacre
EVAC = {}                                                   # MissionID -> (pasajeros, hora de aceptarla)
EVS = {"day": None, "m": 0, "n": 0, "cr": 0, "s": 0}        # evacuaciones entregadas hoy

def _es_evac(e):
    n = (e.get("Name") or "").lower()
    return "evacuat" in n or "rescue" in n or (e.get("PassengerType") or "").lower() == "refugee"

def _mass_left():
    return sum(1 for m in MASS.values() if m["k"] < m["n"])

def _mass_done(m):
    if LIVE[0]:
        note("masdone", f"{m['giver']}|{m['target']}|{m['k']}|{m['n']}|{_mass_left()}")

def mass_event(e):
    ev = e.get("event")
    mid = e.get("MissionID")
    if ev == "MissionAccepted":
        if "massacre" in (e.get("Name") or "").lower() and e.get("KillCount"):
            MASS[mid] = {"giver": e.get("Faction") or "?", "target": e.get("TargetFaction") or "?",
                         "n": int(e.get("KillCount") or 0), "k": 0, "exp": iso2epoch(e.get("Expiry")),
                         "cr": e.get("Reward", 0), "t": iso2epoch(e.get("timestamp"))}
        if e.get("PassengerCount") and _es_evac(e):
            EVAC[mid] = (e.get("PassengerCount", 0), iso2epoch(e.get("timestamp")))
            if mid in pax:
                pax[mid]["evac"] = True
    elif ev == "Bounty":
        vic = e.get("VictimFaction") or ""
        usadas = set()
        for m in sorted(MASS.values(), key=lambda m: m["t"] or 0):
            if m["target"] == vic and m["k"] < m["n"] and m["giver"] not in usadas:
                usadas.add(m["giver"])
                m["k"] += 1
                if m["k"] >= m["n"]:
                    _mass_done(m)
    elif ev == "MissionRedirected" and mid in MASS:
        m = MASS[mid]
        if m["k"] < m["n"]:
            m["k"] = m["n"]
            _mass_done(m)
    elif ev in ("MissionCompleted", "MissionAbandoned", "MissionFailed"):
        MASS.pop(mid, None)
        p = EVAC.pop(mid, None)
        if p and ev == "MissionCompleted":
            day = (e.get("timestamp") or "")[:10]
            if EVS["day"] != day:
                EVS.update(day=day, m=0, n=0, cr=0, s=0)
            EVS["m"] += 1; EVS["n"] += p[0]; EVS["cr"] += e.get("Reward", 0)
            EVS["s"] += max(0, (iso2epoch(e.get("timestamp")) or 0) - (p[1] or 0))
    elif ev == "Missions":
        act = {m.get("MissionID") for m in e.get("Active") or []}
        for k in [k for k in MASS if k not in act]:
            MASS.pop(k, None)
        for k in [k for k in EVAC if k not in act]:
            EVAC.pop(k, None)

def mass_pkt():
    now = time.time()
    L = sorted((m for m in MASS.values() if not m["exp"] or m["exp"] > now), key=lambda m: m["t"] or 0)
    return [[m["giver"][:30], m["target"][:30], m["k"], m["n"], m["exp"], m["cr"]] for m in L[:12]]

_handle_b16 = handle

def handle(e):
    _handle_b16(e)
    try:
        mass_event(e)
    except Exception as ex:
        print("masacre/evacuación:", ex, flush=True)

_v096_load()

# ---- v1.0b18 y b27: encontrar el panel (la Pi se anuncia en la red cada 5 s por UDP 5007) ----
HOLA_PORT, HOLA_T0 = 5007, time.time()
PI_AUTO = PI_IP.strip().upper() in ("", "AUTO")
if PI_AUTO:
    PI_IP = ""
PANELES = {}                                                 # ip -> (hora, versión, cmdr)

def mi_ip_hacia(ip):
    """La IP con la que este PC sale hacia esa otra (no manda nada)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect((ip, PORT))
            return so.getsockname()[0]
    except OSError:
        return ""

def misma_red(ip):
    return mi_ip_hacia(ip).rsplit(".", 1)[0] == ip.rsplit(".", 1)[0]

def pi_conocida(now):
    """AUTO y aún sin panel: la IP conocida de la Pi que sea de esta red; a los 10 s sin noticias, la primera."""
    global PI_IP
    if PI_IP or not PI_AUTO:
        return
    PI_IP = next((x for x in PI_CASAS if misma_red(x)), "") or (PI_CASAS[0] if PI_CASAS and now - HOLA_T0 > 10 else "")

def panel_elige(now):
    """A qué panel se manda, con los que se han anunciado en el último minuto.
    IP fija: solo cambia si ese panel se anunciaba y lleva 60 s callado (igual que en la b18).
    AUTO: el de tu comandante. El de otro comandante solo si no hay ninguna IP conocida y en 12 s no aparece el tuyo."""
    vivos = {ip: p for ip, p in list(PANELES.items()) if now - p[0] < 60}
    mio = (ranks.get("cmdr") or "").strip().lower()
    mios = [ip for ip, p in vivos.items() if mio and p[2].strip().lower() == mio]
    if PI_IP in vivos and (not PI_AUTO or PI_IP in mios or not mios):
        return PI_IP
    if PI_IP and PI_IP not in PANELES and (not PI_AUTO or now - HOLA_T0 < 8):
        return PI_IP                                         # IP fija, o la conocida que aún no ha tenido tiempo de anunciarse
    otros = mios or (list(vivos) if not PI_AUTO or (not PI_IP and now - HOLA_T0 > 12) else [])
    return max(otros, key=lambda ip: vivos[ip][0]) if otros else PI_IP

def panel_contesta(now):
    p = PANELES.get(PI_IP)
    return bool(p and now - p[0] < 20)

def hola_loop():
    global PI_IP
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        so.bind(("0.0.0.0", HOLA_PORT))
    except OSError as e:
        print("Autodescubrimiento no disponible:", e, flush=True)
        return
    while True:
        try:
            data, addr = so.recvfrom(256)
        except OSError:
            time.sleep(0.5)
            continue
        if not data.startswith(b"ELITEPANEL-HOLA|"):
            continue
        ver, cmdr = (data[16:].decode("utf-8", "ignore").split("|") + ["", ""])[:2]
        if addr[0] not in PANELES:
            print(time.strftime("%H:%M:%S"), "PANEL EN LA RED:", addr[0], ver, cmdr, flush=True)
        PANELES[addr[0]] = (time.time(), ver, cmdr)
        ip, antes = panel_elige(time.time()), PI_IP
        if ip != antes:
            PI_IP = ip
            print(time.strftime("%H:%M:%S"), "PANEL ENCONTRADO en", ip, *PANELES[ip][1:],
                  f"(antes {antes})" if antes else "", flush=True)

pi_conocida(time.time())
threading.Thread(target=hola_loop, daemon=True).start()

# ---- v1.0b19: abrir EDMC (Inara) si no está abierto ----
EDMC = {"t": 0}

def _edmc_rutas():
    out = []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA"),
                 os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs")):
        if base:
            out.append(os.path.join(base, "EDMarketConnector", "EDMarketConnector.exe"))
    return out

def _abierto(exe):
    import subprocess
    r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {exe}", "/NH"], capture_output=True, text=True, timeout=15,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return exe.lower() in (r.stdout or "").lower()

def _edmc_run(motivo):
    import subprocess
    try:
        if motivo == "inicio" and not _abierto("EliteDangerous64.exe"):
            return                                           # el juego no está abierto: nada
        if _abierto("EDMarketConnector.exe"):
            print("EDMC ya estaba abierto", flush=True)
            return
        exe = EDMC_EXE.strip() or next((p for p in _edmc_rutas() if os.path.isfile(p)), "")
        if not exe or not os.path.isfile(exe):
            print("NO ENCUENTRO EDMC: pon su ruta en EDMC_EXE (arriba del sender)", flush=True)
            note("edmc", "no|" + (exe or ""))
            return
        subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True,
                         creationflags=0x00000008 | 0x00000200)  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        print("EDMC ABIERTO:", exe, flush=True)
        note("edmc", "ok|" + exe)
    except Exception as e:
        print("No he podido abrir EDMC:", e, flush=True)

def edmc_check(motivo):
    if not EDMC_AUTO or os.name != "nt" or (motivo != "inicio" and not LIVE[0]) or time.time() - EDMC["t"] < 60:
        return
    EDMC["t"] = time.time()
    threading.Thread(target=_edmc_run, args=(motivo,), daemon=True).start()

# ---------- v1.0b24: PLANETAS DEL SISTEMA (señales, bio, minería, gravedad, atmósfera, materiales) ----------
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

# ---- v1.0b27: decir si se está enviando y, si no, por qué (en la ventana y en sender_estado.json para control_sender) ----
ESTADO_F = os.path.join(HERE, "sender_estado.json")
VIGILA = {"t0": 0.0, "dicho": None, "tdicho": 0.0, "tf": 0.0, "firma": None, "vistos": {}}

def porque_no(ex):
    """En palabras, por qué no sale nada hacia el panel (None = todo bien)."""
    if ex is not None:
        f = os.path.join(DIR, "Status.json")
        if not os.path.isdir(DIR):
            return f"NO ENCUENTRO LA CARPETA DEL JUEGO: {DIR} (revisa DIR, arriba en elite_sender.py)"
        if not os.path.exists(f):
            return f"NO ENCUENTRO EL JUEGO EN: {DIR} (abre Elite y entra en la partida)"
        if isinstance(ex, ValueError):
            try:
                if not os.path.getsize(f):
                    return "EL JUEGO AÚN NO HA ESCRITO DATOS: entra en la partida"
            except OSError:
                pass
        return f"ERROR {type(ex).__name__}: {ex}"
    if not PI_IP:
        return "BUSCANDO EL PANEL EN LA RED: comprueba que la Pi está encendida y en la misma red que este PC"
    if ENVIO["red"] is not None:
        return f"SIN RED hacia {PI_IP}: {ENVIO['red']}"
    return None

def envio_estado(ex=None):
    """Una vez por vuelta. Avisa si el fallo dura 3 s (un fichero a medio escribir no cuenta) y cuando se arregla."""
    now, hora, V = time.time(), time.strftime("%H:%M:%S"), VIGILA
    pi_conocida(now)
    m = porque_no(ex)
    traza = lambda: "".join(traceback.format_exception(type(ex), ex, ex.__traceback__))
    if ex is not None and not isinstance(ex, (OSError, ValueError)):       # fallo del programa: siempre, 1 vez por minuto
        k = f"{type(ex).__name__}: {ex}"[:120]
        if now - V["vistos"].get(k, 0) > 60:
            V["vistos"][k] = now
            print(hora, traza(), flush=True)
    if m is None:
        if V["dicho"]:
            print(hora, "ENVIANDO OTRA VEZ a", PI_IP, flush=True)
        V["t0"], V["dicho"] = 0.0, None
    else:
        V["t0"] = V["t0"] or now
        if now - V["t0"] >= 3 and m != V["dicho"] and (V["dicho"] is None or now - V["tdicho"] > 30):
            V["dicho"], V["tdicho"] = m, now
            print(hora, "NO ENVÍO ·", m, flush=True)
            if isinstance(ex, (OSError, ValueError)) and m.startswith("ERROR"):
                print(traza(), flush=True)
    ok = V["dicho"] is None and now - ENVIO["ok"] < 5
    firma = (ok, V["dicho"], PI_IP, panel_contesta(now))
    if firma != V["firma"] or now - V["tf"] > 5:
        V["firma"], V["tf"] = firma, now
        try:
            with open(ESTADO_F + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"t": now, "ok": ok, "txt": V["dicho"] or "", "ip": PI_IP, "panel": firma[3], "ver": SENDER_VER},
                          fh, ensure_ascii=False)
            os.replace(ESTADO_F + ".tmp", ESTADO_F)
        except OSError:
            pass                                             # lo está leyendo la ventana: a la próxima

print("Sender", SENDER_VER)

print("Leyendo journals...")
startup_scan()
LIVE[0] = True
edmc_check("inicio")
threading.Thread(target=as_vigila, daemon=True).start()
threading.Thread(target=fetch_edsm, args=(explo["system"],), daemon=True).start()
print("Enviando a", PI_IP or "(buscando el panel en la red...)", PORT, "(AUTO)" if PI_AUTO else "", flush=True)
if not PI_AUTO and PI_IP.startswith("192.168.") and mi_ip_hacia(PI_IP) and not misma_red(PI_IP):
    print(f'OJO: {PI_IP} no es de la red de este PC ({mi_ip_hacia(PI_IP)}). Pon PI_IP = "AUTO" y buscará la Pi solo.', flush=True)
last_info = None
while True:
    try:
        with open(os.path.join(DIR, "Status.json"), encoding="utf-8") as f:
            st = json.load(f)
        cur_st.clear(); cur_st.update(st)     # antes del journal: posicion fresca para ScanOrganic
        tail_journal()
        load_cargo()
        load_backpack()
        check_missions()
        check_ops()
        edsm_retry()
        xfer_check()
        menu_check()
        day_check()
        play_alive()
        check_risk()
        now = time.time()
        pkt = {"Flags": st.get("Flags", 0), "Flags2": st.get("Flags2", 0), "Fuel": st.get("Fuel"),
               "Pips": st.get("Pips"), **info, "pcnow": time.time(), "viajes": vj_pkt(), "target": target_pkt(), "fighter": fighter,
               "route": route_ahead()[:12], "routen": len(route_ahead()), "routeend": (route_ahead() or [None])[-1],
               "curstar": cur_star[0], "sqcarrier": sqcarrier, **v096_pkt(), "market_edsm": market_edsm, "market_prev": market_prev, "dstinfo": dst_info(st), "balance": st.get("Balance"),
               "explo": explo_pkt(), "orbits": orbits_pkt(), "body": st.get("BodyName"),
               "gui": st.get("GuiFocus", 0), "notes": notes, "ranks": ranks, "edsm": edsm["status"], "station": station, "mining": mining, "sess": sess,
               "bio": bio_pkt(st), "sysbio": sysbio_pkt(), "live": live_pkt(st),
               "mats": mats_pkt(), "carrier": carrier_pkt(), "market": market, "rings": rings_pkt(st), "dest": dest_pkt(st), "sysinfo": sysinfo, "ppme": ppme,
               "pack": {k: v for k, v in pack.items() if k != "raw"}, "srvmats": srvmats_pkt(), "combat": combat_pkt(), "footcz": footcz_pkt(), "ops": ops_pkt(), "exdiary": exdiary_pkt(), "routeinfo": routeinfo_pkt(), "alien": alien_pkt(), "friends": friends_pkt(), "mycg": mycg_pkt(), "binds": binds_pkt(), "squad": squad, "inara": inara_pkt(), "naves": naves_pkt(), "asviaje": asv_pkt(), "taxi": taxi_pkt(), "career": career_pkt(),
               "cargo": cargo[:40], "cargok": cargok, "pax": pax_pkt(), "colonia": col_pkt(), "colsys": colsys_pkt(), "colbuy": COLBUY, "matsall": mats, "cuerpo": cuerpo_pkt(st), "outfit": OUTFIT, "mktall": MKTALL, "rutaext": rutaext_pkt(), "scb": SCB, "mtrack": music["track"], "masacre": mass_pkt(), "evac": EVS,
               "missions": sorted(([n[:60], d, x] for n, d, x in missions.values() if not x or x > now),
                                  key=lambda m: m[2] or 9e12)[:20]}
        send(pkt)
        envio_estado()
        summary = (explo["system"], len(explo["bodies"]), len(pkt["orbits"]))
        if summary != last_info:          # solo escribe cuando cambia algo
            last_info = summary
            size = len(json.dumps(pkt).encode())
            comp = len(zlib.compress(json.dumps(pkt).encode(), 6))
            print(time.strftime("%H:%M:%S"), f"sistema: {explo['system']}  cuerpos escaneados: {len(explo['bodies'])}"
                  f"  orbitas: {len(pkt['orbits'])}  paquete: {size} bytes (comprimido {comp})" + ("  <-- DEMASIADO GRANDE" if comp >= 60000 else ""),
                  flush=True)
    except Exception as ex:
        envio_estado(ex)
    time.sleep(0.25)
