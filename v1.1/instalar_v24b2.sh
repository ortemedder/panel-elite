#!/bin/bash
# Panel v2.4b2 · aviso CAZA DESTRUIDO (copiloto) y CAZA LISTO. Se pone ENCIMA de la v2.4b1 (solo añade la parte 66).
# Uso: bash ~/panel_v2.4b2/instalar_v24b2.sh
set -u
ORIG="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/panel-v11"
[ -f "$DEST/panel_run.py" ] || { echo "No encuentro ~/panel-v11"; exit 1; }
sudo chown -R "$(id -un)": "$DEST" 2>/dev/null
mkdir -p "$DEST/copias"
COPIA="$DEST/copias/codigo_v2.4b1_$(date +%Y%m%d_%H%M).tar.gz"
tar -czf "$COPIA" -C "$DEST" panel.py panel_run.py partes && echo "== Copia del codigo: $COPIA"
cp "$ORIG/partes/66_aviso_caza_v24b2.py" "$DEST/partes/" || { echo "¡OJO! No se ha podido copiar"; exit 1; }
sudo systemctl restart elite-panel && echo "== Panel v2.4b2 arrancado. Log: ~/panel-v11/panel.log"
echo "Para volver atras: rm $DEST/partes/66_aviso_caza_v24b2.py && sudo systemctl restart elite-panel"
