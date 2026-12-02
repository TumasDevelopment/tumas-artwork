#!/usr/bin/env python3
"""Genera dalla definizione delle palette i file usati da Tumas OS.

Uso: python3 -I scripts/genera.py <cartella tumas-artwork> <cartella di uscita>

Per ogni palette (palettes/*.toml) e per ogni sua variante crea:
  - color-schemes/<Nome><Variante>.colors   schema colori di KDE Plasma
  - wallpapers/<Nome>/metadata.json         pacchetto sfondo di Plasma, con
    contents/images/3840x2160.svg (chiaro) e contents/images_dark/ (scuro).
    Gli SVG vengono poi convertiti in PNG da scripts/genera-png.sh.
  - konsole/<Nome><Variante>.colorscheme    schema colori del terminale Konsole
    (16 colori ANSI ricavati dai ruoli della palette, contrasto verificato)
  - icons/<Nome><Variante>/                 tema di icone: Breeze (chiaro o scuro)
    con il logo della palette come icona "tumas-os" (pulsante Start, ecc.)
  - look-and-feel/org.tumas.<nome><variante>.desktop/   parti del tema globale
    legate alla palette (metadata.json, contents/defaults e la schermata di
    avvio contents/splash); il resto viene dal tema di Fedora, in tumas-image
  - palettes.json                           riepilogo per gli strumenti Tumas

Richiede Python 3.11 o successivo (modulo tomllib).
"""

import json
import shutil
import sys
import tomllib
from pathlib import Path

LARGHEZZA, ALTEZZA = 3840, 2160
NOMI_VARIANTE = {"scuro": "Scuro", "chiaro": "Chiaro"}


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


def luminanza(esadecimale: str) -> float:
    def canale(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canale(c) for c in rgb(esadecimale))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrasto(a: str, b: str) -> float:
    la, lb = sorted((luminanza(a), luminanza(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def schema_konsole(palette: dict, variante: str, v: dict, nome_schema: str) -> str:
    """Schema colori di Konsole: fondo e testo della palette, 16 colori ANSI."""
    scuro = variante == "scuro"
    fondo = v["sfondo"]
    # Gli "intensi" (grassetto, colori 8-15) si allontanano dallo sfondo.
    estremo = "#FFFFFF" if scuro else "#000000"

    def intenso(c: str) -> str:
        return mescola(c, estremo, 0.30 if scuro else 0.25)

    def tenue(c: str) -> str:
        return mescola(c, fondo, 0.40)

    if scuro:
        nero, bianco = v["superficie_alta"], v["testo_secondario"]
        nero_intenso, bianco_intenso = v["testo_debole"], v["testo"]
    else:
        nero, bianco = v["testo"], mescola(v["testo_debole"], fondo, 0.35)
        nero_intenso, bianco_intenso = v["testo_debole"], v["superficie_alta"]

    # Ordine ANSI: nero, rosso, verde, giallo, blu, magenta, ciano, bianco.
    base = [nero, v["errore"], v["successo"], v["avviso"], v["terziario"],
            v["secondario"], v["accento"], bianco]
    intensi = [nero_intenso] + [intenso(c) for c in base[1:7]] + [bianco_intenso]

    # I colori usati per il testo devono restare leggibili sullo sfondo.
    da_verificare = {"testo": v["testo"], "nero intenso": nero_intenso}
    for nome, normale, forte in zip(
            ("rosso", "verde", "giallo", "blu", "magenta", "ciano"), base[1:7], intensi[1:7]):
        da_verificare[nome] = normale
        da_verificare[nome + " intenso"] = forte
    for nome, colore in da_verificare.items():
        rapporto = contrasto(colore, fondo)
        if rapporto < 4.5:
            raise SystemExit(f"{nome_schema}: {nome} {colore} su {fondo} ha contrasto "
                             f"{rapporto:.2f}:1 (minimo 4,5:1)")

    righe = [
        f"# Schema Konsole {palette['nome']} {NOMI_VARIANTE[variante].lower()}, generato da",
        "# tumas-artwork/scripts/genera.py: non modificarlo a mano.",
        "",
    ]

    def voce(nome: str, colore: str) -> None:
        righe.extend([f"[{nome}]", f"Color={kde(colore)}", ""])

    voce("Background", fondo)
    voce("BackgroundFaint", fondo)
    voce("BackgroundIntense", v["superficie"])
    for i in range(8):
        voce(f"Color{i}", base[i])
        voce(f"Color{i}Faint", tenue(base[i]))
        voce(f"Color{i}Intense", intensi[i])
    voce("Foreground", v["testo"])
    voce("ForegroundFaint", v["testo_secondario"])
    voce("ForegroundIntense", v["testo"])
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


def ordine_cartella(cartella: str) -> tuple[int, str]:
    """Ordina le cartelle di un tema di icone per dimensione ("scalable" in fondo)."""
    lato = cartella.split("/")[0].split("x")[0]
    return (int(lato) if lato.isdigit() else 10_000, cartella)


def tema_icone(palette: dict, variante: str, nome_schema: str,
               radice: Path, uscita: Path) -> Path:
    """Tema di icone con il logo della palette come icona "tumas-os".

    Il tema globale della palette lo imposta, così il pulsante Start e
    "Informazioni sul sistema" mostrano il logo della palette attiva. Tutte le
    altre icone arrivano da Breeze. Restituisce il file del logo più grande,
    usato dalla schermata di avvio.
    """
    sorgente = radice / palette["icone_logo"]
    destinazione = uscita / "icons" / nome_schema
    if destinazione.exists():
        shutil.rmtree(destinazione)
    shutil.copytree(sorgente, destinazione)
    cartelle = sorted({p.parent.relative_to(destinazione).as_posix()
                       for p in destinazione.rglob("*") if p.is_file()}, key=ordine_cartella)
    if not cartelle:
        raise SystemExit(f"{nome_schema}: nessuna icona in {sorgente}")

    sezioni = []
    for cartella in cartelle:
        lato = cartella.split("/")[0]
        if lato == "scalable":
            sezioni.append(f"[{cartella}]\nSize=48\nMinSize=8\nMaxSize=512\n"
                           "Context=Applications\nType=Scalable\n")
        else:
            sezioni.append(f"[{cartella}]\nSize={lato.split('x')[0]}\n"
                           "Context=Applications\nType=Fixed\n")
    scuro = variante == "scuro"
    (destinazione / "index.theme").write_text(
        "# Generato da tumas-artwork/scripts/genera.py: non modificarlo a mano.\n"
        "[Icon Theme]\n"
        f"Name={palette['nome']} {NOMI_VARIANTE[variante].lower()}\n"
        f"Comment=Icone Breeze {'scure' if scuro else 'chiare'} con il logo {palette['nome']}\n"
        f"Inherits={'breeze-dark' if scuro else 'breeze'},hicolor\n"
        f"Directories={','.join(cartelle)}\n"
        # Fuori dall'elenco di Impostazioni → Icone (kcms/icons salta i temi
        # nascosti): lo sceglie il tema globale della palette.
        "Hidden=true\n"
        "\n" + "\n".join(sezioni),
        encoding="utf-8")

    vettoriale = sorted(destinazione.glob("scalable/apps/tumas-os.svg"))
    if vettoriale:
        return vettoriale[0]
    return destinazione / cartelle[-1] / "tumas-os.png"


def id_look_and_feel(nome_schema: str) -> str:
    return f"org.tumas.{nome_schema.lower()}.desktop"


def splash_qml(palette: dict, variante: str, v: dict, nome_logo: str) -> str:
    """Schermata di avvio di Plasma (ksplashqml): logo e barra di avanzamento."""
    binario = mescola(v["testo_debole"], v["sfondo"], 0.65)
    return f"""// Schermata di avvio di Plasma per il tema {palette['nome']} {NOMI_VARIANTE[variante].lower()}.
// Generata da tumas-artwork/scripts/genera.py: non modificarla a mano.
import QtQuick

Rectangle {{
    id: radice
    color: "{v['sfondo']}"

    // Fase dell'avvio, aggiornata da ksplashqml mentre Plasma si avvia.
    property int stage

    onStageChanged: {{
        if (stage == 2) {{
            comparsa.running = true;
        }}
    }}

    Item {{
        id: contenuto
        anchors.fill: parent
        opacity: 0

        Image {{
            id: logo
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -32
            width: 144
            height: 144
            sourceSize.width: 288
            sourceSize.height: 288
            fillMode: Image.PreserveAspectFit
            smooth: true
            source: "images/{nome_logo}"
        }}

        Rectangle {{
            id: binario
            anchors.top: logo.bottom
            anchors.topMargin: 56
            anchors.horizontalCenter: parent.horizontalCenter
            width: 200
            height: 4
            radius: 2
            color: "{binario}"

            Rectangle {{
                height: parent.height
                radius: parent.radius
                width: parent.width * Math.min(Math.max(radice.stage - 1, 0), 5) / 5
                color: "{v['accento']}"

                Behavior on width {{
                    NumberAnimation {{ duration: 400; easing.type: Easing.OutCubic }}
                }}
            }}
        }}
    }}

    NumberAnimation {{
        id: comparsa
        target: contenuto
        property: "opacity"
        from: 0
        to: 1
        duration: 500
        easing.type: Easing.InOutQuad
    }}
}}
"""


def look_and_feel(palette: dict, variante: str, v: dict, nome_schema: str,
                  logo: Path, uscita: Path) -> None:
    """Parti del tema globale (look-and-feel) che dipendono dalla palette."""
    id_lnf = id_look_and_feel(nome_schema)
    nome = f"{palette['nome']} {NOMI_VARIANTE[variante].lower()}"
    cartella = uscita / "look-and-feel" / id_lnf
    (cartella / "contents" / "splash" / "images").mkdir(parents=True, exist_ok=True)
    metadati = {
        "KPackageStructure": "Plasma/LookAndFeel",
        "KPlugin": {
            "Authors": [{"Name": "Tumas Development"}],
            "Description": f"Tema {nome} di Tumas OS",
            "Id": id_lnf,
            "License": "GPL-2.0-or-later",
            "Name": nome,
            "Website": "https://tumas.net",
        },
    }
    (cartella / "metadata.json").write_text(
        json.dumps(metadati, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    (cartella / "contents" / "defaults").write_text(
        f"""[kdeglobals][KDE]
widgetStyle=Breeze

[kdeglobals][General]
ColorScheme={nome_schema}

[kdeglobals][Icons]
Theme={nome_schema}

[plasmarc][Theme]
name=default

[Wallpaper]
Image={nome_compatto(palette)}

[kcminputrc][Mouse]
cursorTheme=breeze_cursors

[kwinrc][org.kde.kdecoration2]
library=org.kde.breeze
theme=Breeze

[ksplashrc][KSplash]
Theme={id_lnf}
""", encoding="utf-8")
    nome_logo = "logo" + logo.suffix
    shutil.copyfile(logo, cartella / "contents" / "splash" / "images" / nome_logo)
    (cartella / "contents" / "splash" / "Splash.qml").write_text(
        splash_qml(palette, variante, v, nome_logo), encoding="utf-8")


def anteprima_svg(sfondo: str, v: dict, nome_icona: str) -> str:
    """Anteprima del tema globale per Impostazioni → Tema globale.

    Lo sfondo della palette con sopra una finestra (colori, accento) e il
    pannello di Tumas OS con il logo della palette sul pulsante Start. Stesse
    coordinate dello sfondo (LARGHEZZA x ALTEZZA); genera-png.sh la rimpicciolisce.
    """
    fx, fy, fl, fa = 720, 300, 2400, 1380          # finestra
    testata = 150
    righe = []
    for i, (colore, lunghezza) in enumerate((
            (v["testo"], 1180), (v["testo_secondario"], 1820), (v["testo_secondario"], 1640),
            (v["testo_debole"], 1720), (v["testo_debole"], 1100))):
        spessore = 54 if i == 0 else 34
        y = fy + testata + 140 + i * 120 - (10 if i == 0 else 0)
        righe.append(f'    <rect x="{fx + 160}" y="{y}" width="{lunghezza}" height="{spessore}" '
                     f'rx="{spessore // 2}" fill="{colore}"/>')
    pulsanti_y = fy + fa - 230
    finestra = (
        f'  <clipPath id="forma-finestra"><rect x="{fx}" y="{fy}" width="{fl}" height="{fa}" rx="40"/></clipPath>\n'
        f'  <rect x="{fx}" y="{fy + 24}" width="{fl}" height="{fa}" rx="40" fill="#000000" opacity="0.18"/>\n'
        f'  <g clip-path="url(#forma-finestra)">\n'
        f'    <rect x="{fx}" y="{fy}" width="{fl}" height="{fa}" fill="{v["superficie"]}"/>\n'
        f'    <rect x="{fx}" y="{fy}" width="{fl}" height="{testata}" fill="{v["superficie_alta"]}"/>\n'
        + "".join(
            f'    <circle cx="{fx + fl - 110 - i * 110}" cy="{fy + testata // 2}" r="26" '
            f'fill="{v["testo_debole"]}"/>\n' for i in range(3))
        + "\n".join(righe) + "\n"
        f'    <rect x="{fx + fl - 760}" y="{pulsanti_y}" width="300" height="110" rx="24" '
        f'fill="none" stroke="{v["testo_debole"]}" stroke-width="6"/>\n'
        f'    <rect x="{fx + fl - 420}" y="{pulsanti_y}" width="300" height="110" rx="24" fill="{v["accento"]}"/>\n'
        f'    <rect x="{fx + fl - 350}" y="{pulsanti_y + 40}" width="160" height="30" rx="15" '
        f'fill="{v["testo_su_accento"]}"/>\n'
        f'  </g>\n'
        f'  <rect x="{fx}" y="{fy}" width="{fl}" height="{fa}" rx="40" fill="none" '
        f'stroke="{v["testo_debole"]}" stroke-opacity="0.35" stroke-width="4"/>\n'
    )

    # Pannello fluttuante: Start e applicazioni al centro, notifiche e orologio a destra.
    margine, alto = 40, 176
    py = ALTEZZA - margine - alto
    lato, spazio = 120, 44
    colori_app = (v["accento"], v["secondario"], v["terziario"], v["testo_debole"])
    larghezza_gruppo = (1 + len(colori_app)) * lato + len(colori_app) * spazio
    x0 = (LARGHEZZA - larghezza_gruppo) // 2
    iy = py + (alto - lato) // 2
    app = [f'  <image href="{nome_icona}" x="{x0}" y="{iy}" width="{lato}" height="{lato}" '
           f'preserveAspectRatio="xMidYMid meet"/>']
    for i, colore in enumerate(colori_app, start=1):
        x = x0 + i * (lato + spazio)
        app.append(f'  <rect x="{x + 8}" y="{iy + 8}" width="{lato - 16}" height="{lato - 16}" '
                   f'rx="26" fill="{colore}" opacity="0.9"/>')
    # La finestra aperta è la prima applicazione: indicatore sotto l'icona.
    xa = x0 + (lato + spazio)
    app.append(f'  <rect x="{xa + 30}" y="{py + alto - 22}" width="{lato - 60}" height="10" '
               f'rx="5" fill="{v["accento"]}"/>')
    destra = LARGHEZZA - margine - 60
    pannello = (
        f'  <rect x="{margine}" y="{py}" width="{LARGHEZZA - 2 * margine}" height="{alto}" rx="44" '
        f'fill="{v["superficie"]}" fill-opacity="0.94" stroke="{v["testo_debole"]}" '
        f'stroke-opacity="0.25" stroke-width="3"/>\n'
        + "\n".join(app) + "\n"
        + "".join(f'  <circle cx="{destra - 560 + i * 90}" cy="{py + alto // 2}" r="22" '
                  f'fill="{v["testo_debole"]}"/>\n' for i in range(3))
        + f'  <rect x="{destra - 260}" y="{py + 48}" width="220" height="34" rx="17" fill="{v["testo"]}"/>\n'
        f'  <rect x="{destra - 230}" y="{py + 100}" width="190" height="26" rx="13" fill="{v["testo_debole"]}"/>\n'
    )
    return sfondo.replace("</svg>\n", finestra + pannello + "</svg>\n")


def sfondo_svg(palette: dict, variante: str, v: dict, nome_logo: str | None) -> str:
    """Sfondo astratto: bagliori morbidi nei colori del marchio e nastri curvi."""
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
        lato = 760
        logo = (
            f'  <image href="{nome_logo}" x="{(LARGHEZZA - lato) // 2}" '
            f'y="{(ALTEZZA - lato) // 2 - 60}" width="{lato}" height="{lato}" '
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
        for larghezza, opacita in ((150, 0.06), (70, 0.10), (16, 0.55 if scuro else 0.40)):
            nastri.append(
                f'  <path d="{d}" fill="none" stroke="url(#nastro)" '
                f'stroke-width="{larghezza - i * 4}" stroke-linecap="round" '
                f'opacity="{opacita:.2f}"/>'
            )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGHEZZA}" height="{ALTEZZA}" '
        f'viewBox="0 0 {LARGHEZZA} {ALTEZZA}">\n'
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
                schema_kde(palette, variante, v, nome_schema), encoding="utf-8")
            voce["schemi"][variante] = nome_schema
            (uscita / "konsole" / f"{nome_schema}.colorscheme").write_text(
                schema_konsole(palette, variante, v, nome_schema), encoding="utf-8")
            logo_icona = tema_icone(palette, variante, nome_schema, radice, uscita)
            look_and_feel(palette, variante, v, nome_schema, logo_icona, uscita)
            voce.setdefault("temi_globali", {})[variante] = id_look_and_feel(nome_schema)

            immagini = cartella_sfondo / "contents" / (
                "images_dark" if variante == "scuro" else "images")
            immagini.mkdir(parents=True, exist_ok=True)
            nome_logo = None
            if logo.is_file():
                nome_logo = "logo" + logo.suffix
                shutil.copyfile(logo, immagini / nome_logo)
            sfondo = sfondo_svg(palette, variante, v, nome_logo)
            (immagini / f"{LARGHEZZA}x{ALTEZZA}.svg").write_text(sfondo, encoding="utf-8")

            # Anteprima del tema globale: genera-png.sh la converte in preview.png.
            anteprime = (uscita / "look-and-feel" / id_look_and_feel(nome_schema)
                         / "contents" / "previews")
            anteprime.mkdir(parents=True, exist_ok=True)
            if nome_logo:
                shutil.copyfile(logo, anteprime / nome_logo)
            nome_icona = "icona" + logo_icona.suffix
            shutil.copyfile(logo_icona, anteprime / nome_icona)
            (anteprime / "preview.svg").write_text(
                anteprima_svg(sfondo, v, nome_icona), encoding="utf-8")

        metadati = {
            "KPlugin": {
                "Id": compatto,
                "Name": palette["nome"],
                "Description": f"Sfondo {palette['nome']} di Tumas OS",
                "Authors": [{"Name": "Tumas Development"}],
                "License": "CC-BY-SA-4.0",
            }
        }
        (cartella_sfondo / "metadata.json").write_text(
            json.dumps(metadati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        riepilogo.append(voce)
        print(f"Generata palette {palette['nome']}: schemi {', '.join(voce['schemi'].values())}")

    (uscita / "palettes.json").write_text(
        json.dumps(riepilogo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
