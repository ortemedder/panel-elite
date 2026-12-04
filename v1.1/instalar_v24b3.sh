#!/bin/bash
# Panel v2.4b3 · MINERÍA: edad del dato del asteroide, % ESTIMADO y AGOTADO con negativos. Añade solo la parte 67.
# Uso (Ortem y KORZO): bash ~/panel_v2.4b3/instalar_v24b3.sh
set -u
ORIG="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/panel-v11"
[ -f "$DEST/panel_run.py" ] || { echo "No encuentro ~/panel-v11"; exit 1; }
sudo chown -R "$(id -un)": "$DEST" 2>/dev/null
mkdir -p "$DEST/copias"
COPIA="$DEST/copias/codigo_v2.4b2b_$(date +%Y%m%d_%H%M).tar.gz"
tar -czf "$COPIA" -C "$DEST" panel.py panel_run.py partes && echo "== Copia del codigo: $COPIA"
cp "$ORIG"/partes/*.py "$DEST/partes/" || { echo "¡OJO! No se ha podido copiar"; exit 1; }
sudo systemctl restart elite-panel && echo "== Panel v2.4b3 arrancado. Log: ~/panel-v11/panel.log"
echo "Para volver atras: rm -rf $DEST/partes && tar -xzf $COPIA -C $DEST && sudo systemctl restart elite-panel"
