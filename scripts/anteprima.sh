#!/usr/bin/env bash
# Genera la grafica con Podman e la copia in ./build per vederla sul Mac.
# (Il client Podman di macOS non supporta "podman build --output".)
set -euo pipefail
cd "$(dirname "$0")/.."

podman build -t localhost/tumas-artwork:anteprima .
rm -rf build && mkdir build
contenitore="$(podman create --entrypoint /nessuno localhost/tumas-artwork:anteprima)"
podman cp "$contenitore:/." build/
podman rm "$contenitore" > /dev/null
echo "Grafica generata in $(pwd)/build"
