#!/usr/bin/env python3
"""Genera dalla definizione delle palette i file usati da Tumas OS.

Uso: python3 -I scripts/genera.py <cartella tumas-artwork> <cartella di uscita>

Per ogni palette (palettes/*.toml) e per ogni sua variante crea:
  - color-schemes/<Nome><Variante>.colors   schema colori di KDE Plasma
  - konsole/<Nome><Variante>.colorscheme    schema colori del terminale Konsole
  - wallpapers/<Nome>/metadata.json         pacchetto sfondo di Plasma, con
    contents/images/ (chiaro) e contents/images_dark/ (scuro). In ognuna:
    3840x2160.svg, lo sfondo del desktop, e 5120x2880.jxl.svg e
    1440x2960.jxl.svg, lo sfondo di Plasma Setup al primo avvio (orizzontale
    e verticale). scripts/genera-png.sh li converte in PNG e in JPEG XL.
  - palettes.json                           riepilogo per gli strumenti Tumas

Richiede Python 3.11 o successivo (modulo tomllib).
"""

import json
import re
import shutil
import sys
import tomllib
from pathlib import Path

LARGHEZZA, ALTEZZA = 3840, 2160
LATO_LOGO = 760
NOMI_VARIANTE = {"scuro": "Scuro", "chiaro": "Chiaro"}
NOMI_ANSI = ("nero", "rosso", "verde", "giallo", "blu", "magenta", "ciano", "bianco")
BIANCO, NERO = "#FFFFFF", "#000000"

# Formati degli sfondi: nome del file, larghezza e altezza in pixel e parte del
# disegno da usare (x, y, larghezza, altezza), nelle coordinate 3840x2160 della
# composizione.
# - 3840x2160: sfondo del desktop, del blocco schermo e della schermata di accesso.
# - 5120x2880 e 1440x2960: Plasma Setup cerca proprio questi nomi, in JPEG XL, in
#   wallpapers/Default/contents/images{,_dark}/. Il verticale è il ritaglio
#   centrale della composizione.
# L'estensione prima di ".svg" dice a genera-png.sh il formato finale: senza
# estensione, PNG.
TAGLIO_VERTICALE = ALTEZZA * 1440 / 2960
FORMATI_SFONDO = (
    ("3840x2160.svg", 3840, 2160, (0, 0, LARGHEZZA, ALTEZZA)),
    ("5120x2880.jxl.svg", 5120, 2880, (0, 0, LARGHEZZA, ALTEZZA)),
    ("1440x2960.jxl.svg", 1440, 2960,
     ((LARGHEZZA - TAGLIO_VERTICALE) / 2, 0, TAGLIO_VERTICALE, ALTEZZA)),
)


def rgb(esadecimale: str) -> tuple[int, int, int]:
    h = esadecimale.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def kde(esadecimale: str) -> str:
    """Colore nel formato dei file .colors di KDE: "r,g,b"."""
    return ",".join(str(c) for c in rgb(esadecimale))


def mescola(a: str, b: str, quota_b: float) -> str:
    ra, ga, ba = rgb(a)
    rb, gb, bb = rgb(b)
    m = [round(x + (y - x) * quota_b) for x, y in ((ra, rb), (ga, gb), (ba, bb))]
    return "#{:02X}{:02X}{:02X}".format(*m)


def nome_compatto(palette: dict) -> str:
    return palette["nome"].replace(" ", "")


def gruppo(v: dict, fondo: str, fondo_alt: str) -> dict:
    """Ruoli di colore comuni a quasi tutti i gruppi di uno schema KDE."""
    return {
        "BackgroundNormal": v[fondo],
        "BackgroundAlternate": v[fondo_alt],
        "DecorationFocus": v["accento"],
        "DecorationHover": v["accento_hover"],
        "ForegroundActive": v["accento"],
        "ForegroundInactive": v["testo_debole"],
        "ForegroundLink": v["accento"],
        "ForegroundNegative": v["errore"],
        "ForegroundNeutral": v["avviso"],
        "ForegroundNormal": v["testo"],
        "ForegroundPositive": v["successo"],
        "ForegroundVisited": v["terziario"],
    }


def schema_kde(palette: dict, variante: str, v: dict, nome_schema: str) -> str:
    scuro = variante == "scuro"
    # Nelle varianti scure le viste (liste, campi di testo) sono più scure
    # delle finestre; nelle chiare sono bianche, come in Breeze.
    vista, finestra = ("sfondo", "superficie") if scuro else ("superficie", "sfondo")

    selezione = {k: v["testo_su_accento"] for k in (
        "ForegroundActive", "ForegroundInactive", "ForegroundLink",
        "ForegroundNegative", "ForegroundNeutral", "ForegroundNormal",
        "ForegroundPositive", "ForegroundVisited")}
    selezione.update({
        "BackgroundNormal": v["accento"],
        "BackgroundAlternate": v["accento_hover"],
        "DecorationFocus": v["accento"],
        "DecorationHover": v["accento_hover"],
    })

    # Il gruppo "Complementary" (pannelli, schermate a tutto schermo) è sempre scuro.
    if scuro:
        complementare = gruppo(v, "sfondo", "superficie")
    else:
        complementare = gruppo(v, "sfondo", "superficie")
        complementare.update({
            "BackgroundNormal": v["testo"],
            "BackgroundAlternate": mescola(v["testo"], v["superficie"], 0.12),
            "ForegroundNormal": v["superficie"],
            "ForegroundInactive": mescola(v["superficie"], v["testo"], 0.35),
        })

    intestazione_inattiva = gruppo(v, "superficie", "superficie_alta")
    intestazione_inattiva["ForegroundNormal"] = v["testo_secondario"]

    gruppi = {
        "Colors:Button": gruppo(v, "superficie_alta", "superficie"),
        "Colors:Complementary": complementare,
        "Colors:Header": gruppo(v, "superficie_alta", "superficie"),
        "Colors:Header][Inactive": intestazione_inattiva,
        "Colors:Selection": selezione,
        "Colors:Tooltip": gruppo(v, "superficie_alta", "superficie"),
        "Colors:View": gruppo(v, vista, "superficie_alta"),
        "Colors:Window": gruppo(v, finestra, "superficie_alta"),
    }

    righe = [
        f"# Schema colori {palette['nome']} {NOMI_VARIANTE[variante].lower()}, generato da",
        "# tumas-artwork/scripts/genera.py: non modificarlo a mano.",
        "",
        "[ColorEffects:Disabled]",
        "Color=56,56,56", "ColorAmount=0", "ColorEffect=0", "ContrastAmount=0.65",
        "ContrastEffect=1", "IntensityAmount=0.1", "IntensityEffect=2",
        "",
        "[ColorEffects:Inactive]",
        "ChangeSelectionColor=true", "Color=112,111,110", "ColorAmount=0.025",
        "ColorEffect=2", "ContrastAmount=0.1", "ContrastEffect=2", "Enable=false",
        "IntensityAmount=0", "IntensityEffect=0",
        "",
    ]
    for nome_gruppo, ruoli in gruppi.items():
        righe.append(f"[{nome_gruppo}]")
        righe += [f"{ruolo}={kde(colore)}" for ruolo, colore in sorted(ruoli.items())]
        righe.append("")
    righe += [
        "[General]",
        f"ColorScheme={nome_schema}",
        f"Name={palette['nome']} {NOMI_VARIANTE[variante]}",
        "shadeSortColumn=true",
        "",
        "[KDE]",
        "contrast=4",
        "",
        "[WM]",
        f"activeBackground={kde(v['superficie_alta'])}",
        f"activeBlend={kde(v['accento'])}",
        f"activeForeground={kde(v['testo'])}",
        f"inactiveBackground={kde(v[finestra])}",
        f"inactiveBlend={kde(v['testo_debole'])}",
        f"inactiveForeground={kde(v['testo_debole'])}",
        "",
    ]
    return "\n".join(righe)


def applica_tabella_ansi(colori: list[str], tabella: object, contesto: str) -> None:
    """Valida la tabella e sostituisce i colori indicati."""
    if not isinstance(tabella, dict):
        raise ValueError(f"{contesto}: attesa una tabella di colori ANSI")
    for nome, colore in tabella.items():
        if nome not in NOMI_ANSI:
            raise ValueError(f"{contesto}: chiave ANSI sconosciuta {nome!r}")
        if not isinstance(colore, str) or re.fullmatch(r"#[0-9A-Fa-f]{6}", colore) is None:
            raise ValueError(f"{contesto}: colore non valido per {nome!r}: {colore!r}, atteso #RRGGBB")
        colori[NOMI_ANSI.index(nome)] = colore


def colori_konsole(palette: dict, variante: str, v: dict) -> dict[str, str]:
    """Colori finali di Konsole, incluse le tabelle ANSI facoltative."""
    scuro = variante == "scuro"
    contesto = f"{palette['nome']} {variante}"
    # Colori ANSI predefiniti nell'ordine di NOMI_ANSI. Il blu usa il terziario
    # e il nero e il bianco seguono la variante.
    ansi = [
        v["superficie_alta"] if scuro else v["testo"],
        v["errore"],
        v["successo"],
        v["avviso"],
        v["terziario"],
        v["secondario"],
        v["accento"],
        v["testo_secondario"] if scuro else v["superficie_alta"],
    ]
    applica_tabella_ansi(ansi, v.get("ansi", {}), f"{contesto} [{variante}.ansi]")
    gia_visti = {}
    for nome, colore in zip(NOMI_ANSI, ansi):
        esadecimale = colore.upper()
        if esadecimale in gia_visti:
            raise ValueError(
                f"{contesto}: colori ANSI uguali: {gia_visti[esadecimale]} e {nome} ({esadecimale})"
            )
        gia_visti[esadecimale] = nome

    # Varianti intense: più chiare nelle scure, più scure nelle chiare, cioè con
    # più contrasto sul fondo. Varianti deboli: sfumate verso il fondo.
    verso = BIANCO if scuro else v["testo"]
    intensi = [mescola(c, verso, 0.25) for c in ansi]
    intensi[0] = v["testo_debole"]
    intensi[7] = mescola(v["testo"], BIANCO, 0.5) if scuro else v["superficie"]
    applica_tabella_ansi(
        intensi, v.get("ansi_intensi", {}), f"{contesto} [{variante}.ansi_intensi]"
    )
    deboli = [mescola(c, v["sfondo"], 0.35) for c in ansi]

    voci = {
        "Background": v["sfondo"],
        "BackgroundFaint": v["sfondo"],
        "BackgroundIntense": v["superficie"],
        "Foreground": v["testo"],
        "ForegroundFaint": mescola(v["testo"], v["sfondo"], 0.35),
        "ForegroundIntense": mescola(v["testo"], BIANCO if scuro else NERO, 0.5),
    }
    for i in range(8):
        voci[f"Color{i}"] = ansi[i]
        voci[f"Color{i}Faint"] = deboli[i]
        voci[f"Color{i}Intense"] = intensi[i]
    return voci


def schema_konsole(palette: dict, variante: str, v: dict) -> str:
    """Schema colori di Konsole con ruoli della palette e tabelle ANSI facoltative."""
    voci = colori_konsole(palette, variante, v)
    righe = [
        f"# Schema colori {palette['nome']} {NOMI_VARIANTE[variante].lower()} per Konsole, generato da",
        "# tumas-artwork/scripts/genera.py: non modificarlo a mano.",
        "",
    ]
    for nome, colore in sorted(voci.items()):
        righe += [f"[{nome}]", f"Color={kde(colore)}", ""]
    righe += [
        "[General]",
        "Blur=false",
        "ColorRandomization=false",
        f"Description={palette['nome']} {NOMI_VARIANTE[variante]}",
        "Opacity=1",
        "Wallpaper=",
        "",
    ]
    return "\n".join(righe)


def sfondo_svg(palette: dict, variante: str, v: dict, nome_logo: str | None,
               larghezza: int = LARGHEZZA, altezza: int = ALTEZZA,
               riquadro: tuple = (0, 0, LARGHEZZA, ALTEZZA)) -> str:
    """Sfondo astratto: bagliori morbidi nei colori del marchio e nastri curvi.

    La composizione è sempre disegnata a 3840x2160; larghezza e altezza sono le
    dimensioni del file, riquadro la parte della composizione che lo riempie.
    Il riquadro ha le stesse proporzioni del file, quindi il viewBox basta da
    solo e non serve preserveAspectRatio.
    """
    marchio = list(palette.get("marchio", {}).values())
    colori_marchio = [c for c in marchio if isinstance(c, str)]
    c1 = colori_marchio[1] if len(colori_marchio) > 1 else v["accento"]
    c2 = colori_marchio[2] if len(colori_marchio) > 2 else v["secondario"]
    c3 = v["accento"]
    scuro = variante == "scuro"
    forza = 0.55 if scuro else 0.30
    nastro_a, nastro_b = (c1, c2)

    logo = ""
    if nome_logo:
        lato = LATO_LOGO
        logo = (
            f'  <image href="{nome_logo}" x="{(LARGHEZZA - lato) / 2:.10g}" '
            f'y="{(ALTEZZA - lato) / 2 - 60:.10g}" width="{lato}" height="{lato}" '
            f'preserveAspectRatio="xMidYMid meet"/>\n'
        )

    def bagliore(id_: str, colore: str, cx: int, cy: int, r: int, opacita: float) -> str:
        return (
            f'    <radialGradient id="{id_}" cx="{cx}" cy="{cy}" r="{r}" '
            f'gradientUnits="userSpaceOnUse">\n'
            f'      <stop offset="0" stop-color="{colore}" stop-opacity="{opacita:.2f}"/>\n'
            f'      <stop offset="0.55" stop-color="{colore}" stop-opacity="{opacita * 0.35:.2f}"/>\n'
            f'      <stop offset="1" stop-color="{colore}" stop-opacity="0"/>\n'
            f'    </radialGradient>\n'
        )

    nastri = []
    curve = [
        "M -300 1560 C 700 1180, 1500 1980, 2500 1440 S 3700 980, 4200 1180",
        "M -300 1700 C 800 1360, 1550 2080, 2600 1580 S 3750 1160, 4200 1340",
        "M -300 1420 C 650 1020, 1450 1860, 2450 1300 S 3650 820, 4200 1020",
    ]
    for i, d in enumerate(curve):
        for spessore, opacita in ((150, 0.06), (70, 0.10), (16, 0.55 if scuro else 0.40)):
            nastri.append(
                f'  <path d="{d}" fill="none" stroke="url(#nastro)" '
                f'stroke-width="{spessore - i * 4}" stroke-linecap="round" '
                f'opacity="{opacita:.2f}"/>'
            )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{larghezza}" height="{altezza}" '
        f'viewBox="{" ".join(f"{n:.10g}" for n in riquadro)}">\n'
        f'  <defs>\n'
        + bagliore("b1", c1, 900, 500, 1500, forza)
        + bagliore("b2", c2, 3100, 700, 1400, forza)
        + bagliore("b3", c3, 1900, 1900, 1600, forza * 0.8)
        + f'    <linearGradient id="nastro" x1="0" y1="0" x2="{LARGHEZZA}" y2="0" '
        f'gradientUnits="userSpaceOnUse">\n'
        f'      <stop offset="0" stop-color="{nastro_a}"/>\n'
        f'      <stop offset="0.5" stop-color="{c3}"/>\n'
        f'      <stop offset="1" stop-color="{nastro_b}"/>\n'
        f'    </linearGradient>\n'
        f'  </defs>\n'
        f'  <rect width="{LARGHEZZA}" height="{ALTEZZA}" fill="{v["sfondo"]}"/>\n'
        f'  <rect width="{LARGHEZZA}" height="{ALTEZZA}" fill="url(#b1)"/>\n'
        f'  <rect width="{LARGHEZZA}" height="{ALTEZZA}" fill="url(#b2)"/>\n'
        f'  <rect width="{LARGHEZZA}" height="{ALTEZZA}" fill="url(#b3)"/>\n'
        + "\n".join(nastri) + "\n"
        + logo
        + "</svg>\n"
    )


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    radice, uscita = Path(sys.argv[1]), Path(sys.argv[2])
    (uscita / "color-schemes").mkdir(parents=True, exist_ok=True)
    (uscita / "konsole").mkdir(parents=True, exist_ok=True)
    riepilogo = []

    for percorso in sorted((radice / "palettes").glob("*.toml")):
        with percorso.open("rb") as f:
            palette = tomllib.load(f)
        compatto = nome_compatto(palette)
        logo = radice / palette["logo"]
        cartella_sfondo = uscita / "wallpapers" / compatto
        voce = {"id": palette["id"], "nome": palette["nome"], "sito": palette["sito"],
                "predefinita": palette.get("predefinita", False),
                "variante_predefinita": palette["variante_predefinita"],
                "sfondo": compatto, "schemi": {}}

        for variante in ("chiaro", "scuro"):
            if variante not in palette:
                continue
            v = palette[variante]
            nome_schema = f"{compatto}{NOMI_VARIANTE[variante]}"
            (uscita / "color-schemes" / f"{nome_schema}.colors").write_text(
                schema_kde(palette, variante, v, nome_schema), encoding="utf-8", newline="\n")
            (uscita / "konsole" / f"{nome_schema}.colorscheme").write_text(
                schema_konsole(palette, variante, v), encoding="utf-8", newline="\n")
            voce["schemi"][variante] = nome_schema

            immagini = cartella_sfondo / "contents" / (
                "images_dark" if variante == "scuro" else "images")
            immagini.mkdir(parents=True, exist_ok=True)
            nome_logo = None
            if logo.is_file():
                nome_logo = "logo" + logo.suffix
                shutil.copyfile(logo, immagini / nome_logo)
            for nome_file, larghezza, altezza, riquadro in FORMATI_SFONDO:
                (immagini / nome_file).write_text(
                    sfondo_svg(palette, variante, v, nome_logo, larghezza, altezza, riquadro),
                    encoding="utf-8", newline="\n")

        metadati = {
            "KPlugin": {
                "Id": compatto,
                "Name": palette["nome"],
                "Description": f"Sfondo {palette['nome']} di Tumas OS",
                "Authors": [{"Name": "Tumas Development"}],
                "License": "GPL-3.0-only",
            }
        }
        (cartella_sfondo / "metadata.json").write_text(
            json.dumps(metadati, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8", newline="\n")
        riepilogo.append(voce)
        print(f"Generata palette {palette['nome']}: schemi {', '.join(voce['schemi'].values())}")

    (uscita / "palettes.json").write_text(
        json.dumps(riepilogo, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
