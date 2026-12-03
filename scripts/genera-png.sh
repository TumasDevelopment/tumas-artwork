#!/usr/bin/env bash
# Converte gli sfondi SVG creati da genera.py in PNG o in JPEG XL e rimuove i
# file di lavoro. Il nome dice il formato: 3840x2160.svg diventa 3840x2160.png,
# 5120x2880.jxl.svg diventa 5120x2880.jxl.
# Uso: scripts/genera-png.sh <cartella di uscita di genera.py>
# Richiede rsvg-convert e cjxl (pacchetti librsvg2-tools e libjxl-utils su Fedora).
set -euo pipefail

uscita="${1:?indica la cartella di uscita di genera.py}"
command -v rsvg-convert > /dev/null || { echo "Manca rsvg-convert (pacchetto librsvg2-tools)" >&2; exit 1; }
command -v cjxl > /dev/null || { echo "Manca cjxl (pacchetto libjxl-utils)" >&2; exit 1; }

# Solo gli sfondi, che hanno le dimensioni nel nome (il logo può essere un SVG).
find "$uscita/wallpapers" -name '[0-9]*x[0-9]*.svg' -print0 | while IFS= read -r -d '' svg; do
    nome="$(basename "${svg%.svg}")"             # 3840x2160 oppure 5120x2880.jxl
    dimensioni="${nome%.jxl}"                    # 3840x2160 oppure 5120x2880
    png="$(dirname "$svg")/${dimensioni}.png"
    rsvg-convert --width "${dimensioni%x*}" --height "${dimensioni#*x}" \
        --output "$png" "$svg"
    rm -f "$svg"
    if [ "$nome" != "$dimensioni" ]; then
        # JPEG XL con perdita minima (distanza 1, "visivamente senza perdita").
        jxl="${png%.png}.jxl"
        cjxl "$png" "$jxl" -d 1 --quiet
        rm -f "$png"
        echo "Creato ${jxl#"$uscita"/}"
    else
        echo "Creato ${png#"$uscita"/}"
    fi
done

# I loghi servivano solo durante la conversione.
find "$uscita/wallpapers" -name 'logo.*' -delete
