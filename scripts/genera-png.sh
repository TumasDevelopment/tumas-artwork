#!/usr/bin/env bash
# Converte in PNG gli sfondi SVG creati da genera.py e rimuove i file di lavoro.
# Uso: scripts/genera-png.sh <cartella di uscita di genera.py>
# Richiede rsvg-convert (pacchetto librsvg2-tools su Fedora).
set -euo pipefail

uscita="${1:?indica la cartella di uscita di genera.py}"

# Solo gli sfondi, che hanno le dimensioni nel nome (il logo può essere un SVG).
find "$uscita/wallpapers" -name '[0-9]*x[0-9]*.svg' -print0 | while IFS= read -r -d '' svg; do
    png="${svg%.svg}.png"
    dimensioni="$(basename "${svg%.svg}")"        # per esempio 3840x2160
    rsvg-convert --width "${dimensioni%x*}" --height "${dimensioni#*x}" \
        --output "$png" "$svg"
    rm -f "$svg"
    echo "Creato ${png#"$uscita"/}"
done

# I loghi servivano solo durante la conversione.
find "$uscita/wallpapers" -name 'logo.*' -delete
