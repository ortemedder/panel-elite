#!/usr/bin/env python3
# Sender v1.0 beta 25 (desde la beta 24), para el panel v2.6b:
# - EXOBIOLOGÍA: la 3.ª muestra (Analyse) también guarda su posición, y las especies terminadas se quedan
#   con sus 3 puntos («hechas») hasta dejar el planeta (LeaveBody, salto o muerte).
# Uso:  python patch_sender_v100b25.py elite_sender.py   (deja una copia elite_sender.py.bak100b24)
import shutil, sys
P = sys.argv[1] if len(sys.argv) > 1 else "elite_sender.py"
s = open(P, encoding="utf-8").read()
if 'SENDER_VER = "v1.0b25"' in s:
    sys.exit("Ya estaba aplicado")
if 'SENDER_VER = "v1.0b24"' not in s:
    sys.exit("Este parche es para el sender v1.0b24 (aplica antes patch_sender_v100b24.py)")
shutil.copy(P, P + ".bak100b24")

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit(f"No encuentro ({s.count(old)}): " + old[:70])
    s = s.replace(old, new)

rep('SENDER_VER = "v1.0b24"', 'SENDER_VER = "v1.0b25"')
rep('''"body": None, "ship": None, "footfall": {}}''',
    '''"body": None, "ship": None, "footfall": {}, "hechas": []}''')
rep('''        bio["body"] = bio["ship"] = None; bio_reset_sample()
''', '''        bio["body"] = bio["ship"] = None; bio_reset_sample(); bio["hechas"] = []   # v1.0b25
''')
rep('''        if e.get("ScanType") == "Analyse":
            bio.update(step=3, pts=[]); bio["unsold"] += 1
''', '''        if e.get("ScanType") == "Analyse":
            p3 = list(bio["pts"][-2:])                          # v1.0b25: 3.ª muestra y especie terminada
            if LIVE[0] and cur_st.get("Latitude") is not None:
                p3.append([cur_st["Latitude"], cur_st["Longitude"]])
            if p3:
                bio["hechas"] = (bio["hechas"] + [{"sp": sp, "pts": [[round(a_, 6), round(b_, 6)] for a_, b_ in p3]}])[-12:]
            bio.update(step=3, pts=[]); bio["unsold"] += 1
''')
rep('''    elif ev in ("SellOrganicData", "Died"):
        bio["unsold"] = bio["unsold_cr"] = 0
''', '''    elif ev in ("SellOrganicData", "Died"):
        bio["unsold"] = bio["unsold_cr"] = 0
        if ev == "Died":
            bio["hechas"] = []                                  # v1.0b25
''')
rep('''"pts": bio["pts"][-3:],
''', '''"pts": bio["pts"][-3:], "hechas": bio["hechas"],
''')
open(P, "w", encoding="utf-8").write(s)
print("Sender actualizado a v1.0b25 (copia en", P + ".bak100b24)")
