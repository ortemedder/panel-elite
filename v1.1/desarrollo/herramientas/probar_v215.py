#!/usr/bin/env python3
"""Prueba de la v2.15 (parte 84): EMITIR en un Echo Show.  Uso: python3 probar_v215.py PANEL.py  [servir [sinmudo]]
Sin «servir» mira la página que manda la Pi. Con «servir» deja la web en el 18080 para abrirla con un navegador."""
import os, sys, threading, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RT = time.time; servir, sinmudo = "servir" in sys.argv, "sinmudo" in sys.argv
import cargar
P = cargar.cargar(os.path.abspath(sys.argv[1])); time.time = RT
fallos = 0
def di(txt, bien):
    global fallos
    fallos += not bien
    print(("OK   " if bien else "MAL  ") + txt)
P.STREAM_PORT = 18080
P.load_cfg(); P.cfg["stream"] = True; di("de fábrica viene apagado", P.opt_on("webalexa") is False)
P.cfg["ev"]["webalexa"] = True; P.load_cfg(); di("si lo enciendes, no se vuelve a apagar al arrancar", P.opt_on("webalexa"))
if sinmudo: P.cfg["ev"]["webalexa"] = False
P.stream_start(); assert P.stream["srv"], "el puerto 18080 está ocupado: cierra la otra prueba"
S = P.pygame.Surface((1280, 800)); S.fill((40, 20, 0)); P.pygame.draw.rect(S, (255, 140, 0), S.get_rect(), 6)
toques = []; P.remote_tap = lambda *a: (toques.append(a), print("TOQUE", *a, flush=True))
def fotogramas():
    while True:
        with P.stream_lock:
            P.stream["small"] = P.stream["big"] = S; P.stream["seq"] += 1
        time.sleep(0.1)
threading.Thread(target=fotogramas, daemon=True).start()
if servir:
    print("sirviendo", flush=True); time.sleep(3600)
def pag(r="/"): return urllib.request.urlopen("http://127.0.0.1:18080" + r, timeout=5).read().decode()
h = pag()
di("lleva pantalla completa, audio mudo, voz y reconexión", all(t in h for t in ("requestFullscreen", "wavMudo", "/avisos", "/vivo?k=")))
di("la pequeña sigue pidiendo /panel", "data-src='/panel'" in pag("/?pequena"))
P.cfg["ev"]["webalexa"] = False
di("apagado en ALERTAS: sin audio mudo, con pantalla completa", "SILK && false" in pag() and "requestFullscreen" in pag())
di("apagado: la pequeña sigue en /panel", "data-src='/panel'" in pag("/?pequena"))
P.cfg["ev"]["webalexa"] = True
di("encendido otra vez", "SILK && /*MUDO*/true" in pag())
print("PRUEBA OK" if not fallos else f"PRUEBA CON {fallos} FALLOS")
os._exit(1 if fallos else 0)
