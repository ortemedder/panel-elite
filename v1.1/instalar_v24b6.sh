#!/bin/bash
# Panel v2.4b6 · AUTOSALTO: media SIN REPOSTAR (parte 69, era la v2.4b5b) y cuadro AUTOSALTO en el tablero de 4 (parte 70). Sender v1.0b23 igual.
# Uso (Ortem y KORZO): bash ~/panel_v2.4b6/instalar_v24b6.sh
set -u
ORIG="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/panel-v11"
[ -f "$DEST/panel_run.py" ] || { echo "No encuentro ~/panel-v11"; exit 1; }
sudo chown -R "$(id -un)": "$DEST" 2>/dev/null
mkdir -p "$DEST/copias"
COPIA="$DEST/copias/codigo_v2.4b5_$(date +%Y%m%d_%H%M).tar.gz"
tar -czf "$COPIA" -C "$DEST" panel.py panel_run.py partes && echo "== Copia del codigo: $COPIA"
cp "$ORIG"/partes/*.py "$DEST/partes/" || { echo "¡OJO! No se ha podido copiar"; exit 1; }
sudo systemctl restart elite-panel && echo "== Panel v2.4b6 arrancado. Log: ~/panel-v11/panel.log"
echo "Para volver atras: rm -rf $DEST/partes && tar -xzf $COPIA -C $DEST && sudo systemctl restart elite-panel"
