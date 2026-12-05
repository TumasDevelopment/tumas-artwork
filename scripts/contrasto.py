#!/usr/bin/env python3
"""Verifica il contrasto delle palette Tumas nel quadro dell'European Accessibility
Act (direttiva UE 2019/882), usando come riferimento tecnico EN 301 549 V3.2.1,
armonizzata ai sensi della direttiva UE 2016/2102.
Per web e software, le clausole 9.1.4.3 / 11.1.4.3 e 9.1.4.11 / 11.1.4.11
richiamano i criteri WCAG 2.1 AA 1.4.3 e 1.4.11. Le WCAG 2.2 AA mantengono
le stesse soglie. Il controllo usa 4,5:1 per tutti i testi, anche se il minimo
per il testo grande è 3:1, perché la dimensione finale non è nota.

Uso: python3 -I scripts/contrasto.py palettes/

Regole controllate per ogni variante (chiaro/scuro) di ogni palette:
  - testi (testo, testo_secondario, testo_debole) su sfondo, superficie e
    superficie_alta: almeno 4,5:1 (criterio 1.4.3, testo normale);
  - colori usati come testo (accento, secondario, terziario, errore, avviso,
    successo) su sfondo, superficie e superficie_alta: almeno 4,5:1;
  - testo_su_accento su accento e accento_hover: almeno 4,5:1;
  - accento_hover su sfondo: almeno 3:1 (criterio 1.4.11, componenti grafici);
  - Konsole: Foreground, ForegroundIntense e colori ANSI normali e intensi
    effettivi su Background, almeno 4,5:1. Sono esclusi i colori usati come
    fondo (Color0 e Color0Intense nello scuro, Color7 e Color7Intense nel
    chiaro) e le voci Faint, destinate al testo attenuato (SGR 2).

Esce con codice 1 se una regola non è rispettata.
Richiede Python 3.11 o successivo (modulo tomllib).
"""

import importlib.util
import sys
import tomllib
from pathlib import Path

# Con python3 -I la cartella dello script non è in sys.path.
_specifica = importlib.util.spec_from_file_location("genera", Path(__file__).with_name("genera.py"))
genera = importlib.util.module_from_spec(_specifica)
_specifica.loader.exec_module(genera)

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


def controlla_variante(nome: str, palette: dict, variante: str) -> list[str]:
    v = palette[variante]
    errori = []
    mancanti = [k for k in CHIAVI if k not in v]
    if mancanti:
        return [f"{nome}: chiavi mancanti: {', '.join(mancanti)}"]

    def regola(colori: dict[str, str], primo: str, secondo: str, minimo: float) -> None:
        c = contrasto(colori[primo], colori[secondo])
        if c < minimo:
            errori.append(
                f"{nome}: {primo} {colori[primo]} su {secondo} {colori[secondo]} = {c:.2f}:1 "
                f"(minimo {minimo}:1)"
            )

    for t in TESTI + COLORI_COME_TESTO:
        for s in SFONDI:
            regola(v, t, s, 4.5)
    regola(v, "testo_su_accento", "accento", 4.5)
    regola(v, "testo_su_accento", "accento_hover", 4.5)
    regola(v, "accento_hover", "sfondo", 3.0)

    try:
        konsole = genera.colori_konsole(palette, variante, v)
    except ValueError as errore:
        return errori + [str(errore)]

    for voce in ("Foreground", "ForegroundIntense"):
        regola(konsole, voce, "Background", 4.5)
    # Il nero nello scuro e il bianco nel chiaro fanno da fondo.
    # Le voci Faint sono volutamente escluse: sono per il testo attenuato (SGR 2).
    indice_fondo = 0 if variante == "scuro" else 7
    for indice in range(8):
        if indice != indice_fondo:
            regola(konsole, f"Color{indice}", "Background", 4.5)
            regola(konsole, f"Color{indice}Intense", "Background", 4.5)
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
        palette.setdefault("nome", percorso.stem)
        varianti = [k for k in ("scuro", "chiaro") if k in palette]
        if palette.get("variante_predefinita") not in varianti:
            errori.append(f"{percorso.name}: variante_predefinita non valida")
        for var in varianti:
            nome = f"{palette['nome']} ({var})"
            trovati = controlla_variante(nome, palette, var)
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
    print(f"\nTutte le {len(file_palette)} palette rispettano i requisiti di contrasto "
          "di EN 301 549 (WCAG 2.1 AA) verificati da questo script.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
