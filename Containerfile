# Genera la grafica di Tumas OS dalle palette, in un ambiente Fedora uguale a
# quello usato per costruire il sistema.
#
# Anteprima sul Mac (i file finiscono in ./build):
#   scripts/anteprima.sh
#
# tumas-image esegue gli stessi script nella sua fase "grafica".

FROM registry.fedoraproject.org/fedora:45 AS strumenti
RUN dnf5 install -y --setopt=install_weak_deps=False python3 librsvg2-tools libjxl-utils \
    && dnf5 clean all

FROM strumenti AS genera
COPY palettes /artwork/palettes
COPY logos /artwork/logos
COPY scripts /artwork/scripts
RUN python3 -I /artwork/scripts/contrasto.py /artwork/palettes \
    && python3 -I /artwork/scripts/genera.py /artwork /out \
    && bash /artwork/scripts/genera-png.sh /out \
    && python3 -I /artwork/scripts/genera-sistema.py /artwork /out

FROM scratch
COPY --from=genera /out /
