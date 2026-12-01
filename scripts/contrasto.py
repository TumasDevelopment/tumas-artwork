#!/usr/bin/env python3
"""Verifica il contrasto delle palette Tumas secondo le WCAG 2.2, livello AA.

Uso: python3 -I scripts/contrasto.py palettes/

Regole controllate per ogni variante (chiaro/scuro) di ogni palette:
  - testi (testo, testo_secondario, testo_debole) su sfondo, superficie e
    superficie_alta: almeno 4,5:1 (criterio 1.4.3, testo normale);
  - colori usati come testo (accento, secondario, terziario, errore, avviso,
    successo) su sfondo e superficie: almeno 4,5:1;
  - testo_su_accento su accento e accento_hover: almeno 4,5:1;
  - accento_hover su sfondo: almeno 3:1 (criterio 1.4.11, componenti grafici).

Esce con codice 1 se una regola non è rispettata.
Richiede Python 3.11 o successivo (modulo tomllib).
"""

import sys
import tomllib
from pathlib import Path

CHIAVI = (
    "sfondo", "superficie", "superficie_alta",
    "testo", "testo_secondario", "testo_debole",
    "accento", "accento_hover", "testo_su_accento",
    "secondario", "terziario", "errore", "avviso", "successo",
)

TESTI = ("testo", "testo_secondario", "testo_debole")
SFONDI = ("sfondo", "superficie", "superficie_alta")
COLORI_COME_TESTO = ("accento", "secondario", "terziario", "errore", "avviso", "successo")


def rgb(esadecimale: str) -> tuple[int, int, int]:
    h = esadecimale.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"colore non valido: {esadecimale!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def luminanza(esadecimale: str) -> float:
    """Luminanza relativa secondo la definizione WCAG."""
    def canale(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = (canale(c) for c in rgb(esadecimale))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrasto(a: str, b: str) -> float:
    la, lb = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def controlla_variante(nome: str, v: dict) -> list[str]:
    errori = []
    mancanti = [k for k in CHIAVI if k not in v]
    if mancanti:
        return [f"{nome}: chiavi mancanti: {', '.join(mancanti)}"]

    def regola(primo: str, secondo: str, minimo: float) -> None:
        c = contrasto(v[primo], v[secondo])
        if c < minimo:
            errori.append(
                f"{nome}: {primo} {v[primo]} su {secondo} {v[secondo]} = {c:.2f}:1 "
                f"(minimo {minimo}:1)"
            )

    for t in TESTI:
        for s in SFONDI:
            regola(t, s, 4.5)
    for t in COLORI_COME_TESTO:
        for s in ("sfondo", "superficie"):
            regola(t, s, 4.5)
    regola("testo_su_accento", "accento", 4.5)
    regola("testo_su_accento", "accento_hover", 4.5)
    regola("accento_hover", "sfondo", 3.0)
    return errori


def main() -> int:
    cartella = Path(sys.argv[1] if len(sys.argv) > 1 else "palettes")
    file_palette = sorted(cartella.glob("*.toml"))
    if not file_palette:
        print(f"Nessuna palette trovata in {cartella}", file=sys.stderr)
        return 1

    errori = []
    for percorso in file_palette:
        with percorso.open("rb") as f:
            palette = tomllib.load(f)
        varianti = [k for k in ("scuro", "chiaro") if k in palette]
        if palette.get("variante_predefinita") not in varianti:
            errori.append(f"{percorso.name}: variante_predefinita non valida")
        for var in varianti:
            nome = f"{palette.get('nome', percorso.stem)} ({var})"
            trovati = controlla_variante(nome, palette[var])
            errori += trovati
            minimo = min(
                contrasto(palette[var][t], palette[var][s]) for t in TESTI for s in SFONDI
            ) if not trovati else 0
            stato = "OK" if not trovati else "ERRORE"
            dettaglio = f" (testo peggiore {minimo:.2f}:1)" if minimo else ""
            print(f"[{stato}] {nome}{dettaglio}")

    if errori:
        print("\nProblemi di contrasto:", file=sys.stderr)
        for e in errori:
            print(f"  - {e}", file=sys.stderr)
        return 1
    print(f"\nTutte le {len(file_palette)} palette rispettano WCAG 2.2 AA.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
