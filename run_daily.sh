#!/usr/bin/env bash
# Lista ofertas nuevas (0 API) y sube el JSON del dia a Google Drive.
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"

hoy=$(date +%F)
mkdir -p output/logs
log="output/logs/run_$hoy.log"
dest=$(grep -E '^APPLYJOB_DRIVE_DEST=' .env | cut -d= -f2-)

# Registro compartido con Duet (hoja "postulaciones" en la carpeta de Drive):
# lo que se postulo por fuera no se vuelve a listar.
if [ -n "$dest" ] && rclone copy "$dest/postulaciones.csv" output/ --drive-export-formats csv >> "$log" 2>&1; then
  .venv/bin/python3 src/applied.py output/postulaciones.csv >> "$log" 2>&1
fi

.venv/bin/python3 cli/run_discover.py >> "$log" 2>&1

# Sesion de LinkedIn caducada: deja un aviso en Drive (lo ve Duet) hasta renovarla.
aviso="output/AVISO_renovar_sesion_linkedin.txt"
if grep -q "Sesion LinkedIn caducada" "$log"; then
  echo "$hoy: la sesion de LinkedIn caduco. En ksa: .venv/bin/python3 scripts/setup_linkedin_session.py" > "$aviso"
  [ -n "$dest" ] && rclone copy "$aviso" "$dest" >> "$log" 2>&1
elif [ -f "$aviso" ]; then
  rm "$aviso"; [ -n "$dest" ] && rclone deletefile "$dest/$(basename "$aviso")" >> "$log" 2>&1
fi

lista="output/cartas/candidates_$hoy.json"
if [ -f "$lista" ] && [ -n "$dest" ]; then
  rclone copy "$lista" "$dest" >> "$log" 2>&1
else
  echo "Sin lista nueva hoy o sin APPLYJOB_DRIVE_DEST en .env" >> "$log"
fi
