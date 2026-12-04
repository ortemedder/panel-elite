#!/bin/bash
# Panel v2.4b4 · ATRAQUE con ficha de la estación (y la v2.4b3 de minería si no la tenías). Partes 67 y 68.
# Uso (Ortem y KORZO): bash ~/panel_v2.4b4/instalar_v24b4.sh
set -u
ORIG="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/panel-v11"
[ -f "$DEST/panel_run.py" ] || { echo "No encuentro ~/panel-v11"; exit 1; }
sudo chown -R "$(id -un)": "$DEST" 2>/dev/null
mkdir -p "$DEST/copias"
COPIA="$DEST/copias/codigo_v2.4b3_$(date +%Y%m%d_%H%M).tar.gz"
tar -czf "$COPIA" -C "$DEST" panel.py panel_run.py partes && echo "== Copia del codigo: $COPIA"
cp "$ORIG"/partes/*.py "$DEST/partes/" || { echo "¡OJO! No se ha podido copiar"; exit 1; }
sudo systemctl restart elite-panel && echo "== Panel v2.4b4 arrancado. Log: ~/panel-v11/panel.log"
echo "Para volver atras: rm -rf $DEST/partes && tar -xzf $COPIA -C $DEST && sudo systemctl restart elite-panel"
