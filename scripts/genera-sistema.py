#!/usr/bin/env python3
"""Genera la grafica di sistema di Tumas OS dalle palette con tabelle [[sistema]].

Uso: python3 -I scripts/genera-sistema.py <cartella tumas-artwork> <cartella di uscita>

Ogni palette può avere una o più tabelle [[sistema]], una per variante. La
prima tabella usa l'id e il nome della palette. Le successive aggiungono
-<variante> all'id e uno spazio seguito da Scuro o Chiaro al nome.

Per ogni tabella crea un tema in <uscita>/sistema/<id>/ con:
  - plymouth/      tema Plymouth "script" con <id>.plymouth, <id>.script,
                   watermark.png (logo con alone) e
                   throbber-0001…0060.png (anello a segmenti, un giro ogni
                   2 secondi). entry.png (campo 305×34) e bullet.png
                   (pallino 10×10) usano i colori della variante. Lo script
                   mostra la richiesta della passphrase in italiano. tumas-image
                   copia capslock.png, keyboard.png e keymap-render.png dal tema spinner.
  - splash/        splash di Plasma: Splash.qml, images/logo.png, images/anello.svg
  - plasma-setup/  tumas-benvenuto.png, immagine della pagina finale di Plasma Setup
  - avatar/        immagini 512×512 per gli account (Impostazioni di sistema, Utenti)
  - anaconda/      grafica dell'installatore: sidebar-bg.png, sidebar-logo.png,
                   topbar-bg.png, anaconda_header.png e fedora.css
e infine <uscita>/sistema/temi.json, l'elenco dei temi generati.

Le immagini nascono come SVG in una cartella temporanea, insieme a una copia del
logo, e diventano PNG con rsvg-convert (pacchetto librsvg2-tools). Nessuna
immagine contiene testo: nell'ambiente di costruzione non ci sono font.

Richiede Python 3.11 o successivo (modulo tomllib).
"""

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

# Il plugin script aggiorna il throbber 50 volte al secondo. Distribuendo i
# 60 fotogrammi su 100 aggiornamenti, l'anello compie un giro ogni 2 secondi.
FOTOGRAMMI_THROBBER = 60
LATO_THROBBER = 72
LATO_WATERMARK = 300
LARGHEZZA_CAMPO = 305
ALTEZZA_CAMPO = 34
LATO_PALLINO = 10
LATO_AVATAR = 512
COLORE = re.compile(r"^#[0-9A-Fa-f]{6}$")
IDENTIFICATIVO = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# --- Colori -------------------------------------------------------------------

def rgb(esadecimale: str) -> tuple[int, int, int]:
    h = esadecimale.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mescola(a: str, b: str, quota_b: float) -> str:
    ra, ga, ba = rgb(a)
    rb, gb, bb = rgb(b)
    m = [round(x + (y - x) * quota_b) for x, y in ((ra, rb), (ga, gb), (ba, bb))]
    return "#{:02X}{:02X}{:02X}".format(*m)


def sfumatura(colori: list[str], t: float) -> str:
    """Colore nel punto t (da 0 a 1) di una sfumatura che passa per tutti i colori."""
    t = min(max(t, 0.0), 1.0)
    posizione = t * (len(colori) - 1)
    i = min(int(posizione), len(colori) - 2)
    return mescola(colori[i], colori[i + 1], posizione - i)


# --- Tema ---------------------------------------------------------------------

@dataclass
class Tema:
    id: str
    nome: str
    sito: str              # dominio del sito, per le descrizioni (tumas.it)
    variante: str
    sfondo: str
    superficie: str
    superficie_alta: str
    accento: str
    testo: str
    anello: list[str]      # banda di colori come sul sito: dalla testa alla coda dell'anello
    bagliore: list[str]    # alone del logo: dall'interno verso l'esterno
    pulsanti: list[str]    # sfumatura dei pulsanti del sito
    logo: str              # nome della copia del logo nella cartella di lavoro
    predefinita: bool = False

    @property
    def prefisso_avatar(self) -> str:
        return "Tumas" if self.predefinita else self.nome


def leggi_temi(palette: dict, percorso: Path, logo: str) -> list[Tema]:
    sistemi = palette["sistema"]
    if not isinstance(sistemi, list) or not sistemi:
        raise ValueError(f"{percorso.name}: usa una o più tabelle [[sistema]]")
    identificativo = palette.get("id", "")
    if not isinstance(identificativo, str) or not IDENTIFICATIVO.match(identificativo):
        raise ValueError(f"{percorso.name}: id {identificativo!r} non valido")
    sito = re.sub(r"^https?://", "", palette["sito"]).rstrip("/")   # solo il dominio
    temi = []
    varianti = set()
    for sistema in sistemi:
        if not isinstance(sistema, dict):
            raise ValueError(f"{percorso.name}: usa una tabella [[sistema]] per variante")
        variante = sistema.get("variante", palette.get("variante_predefinita"))
        if variante not in ("scuro", "chiaro") or not isinstance(palette.get(variante), dict):
            raise ValueError(f"{percorso.name}: [[sistema]] variante {variante!r} non definita")
        if variante in varianti:
            raise ValueError(f"{percorso.name}: [[sistema]] variante {variante!r} ripetuta")
        varianti.add(variante)
        for chiave in ("anello", "bagliore"):
            colori = sistema.get(chiave)
            if (not isinstance(colori, list) or len(colori) < 2
                    or not all(isinstance(c, str) and COLORE.match(c) for c in colori)):
                raise ValueError(
                    f"{percorso.name}: [[sistema]] {variante!r}, {chiave} deve essere un "
                    "elenco di almeno due colori #RRGGBB")
        id_tema, nome = identificativo, palette["nome"]
        if temi:
            id_tema = f"{id_tema}-{variante}"
            nome = f"{nome} {variante.capitalize()}"
        v = palette[variante]
        pulsanti = palette.get("marchio", {}).get("sfumatura_pulsanti", sistema["anello"][:2])
        temi.append(Tema(
            id=id_tema, nome=nome, sito=sito, variante=variante,
            sfondo=v["sfondo"], superficie=v["superficie"], superficie_alta=v["superficie_alta"],
            accento=v["accento"], testo=v["testo"], anello=sistema["anello"], bagliore=sistema["bagliore"],
            pulsanti=pulsanti, logo=logo, predefinita=palette.get("predefinita", False)))
    return temi


# --- Disegno ------------------------------------------------------------------

class Pittore:
    """Scrive gli SVG nella cartella di lavoro e li converte in PNG."""

    def __init__(self, lavoro: Path):
        self.lavoro = lavoro
        self.contatore = 0

    def png(self, svg: str, uscita: Path, larghezza: int, altezza: int) -> None:
        self.contatore += 1
        sorgente = self.lavoro / f"disegno-{self.contatore:04d}.svg"
        sorgente.write_text(svg, encoding="utf-8", newline="\n")
        uscita.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["rsvg-convert", "--width", str(larghezza), "--height", str(altezza),
             "--format", "png", "--output", str(uscita), str(sorgente)],
            check=True)
        sorgente.unlink()


def documento(larghezza: float, altezza: float, defs: str, corpo: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{larghezza:g}" height="{altezza:g}" '
        f'viewBox="0 0 {larghezza:g} {altezza:g}">\n'
        f'<defs>\n{defs}</defs>\n{corpo}</svg>\n'
    )


def punto(cx: float, cy: float, r: float, gradi: float) -> tuple[float, float]:
    """Punto della circonferenza: 0 gradi a ore 12, gradi crescenti in senso orario."""
    a = math.radians(gradi)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def arco(cx: float, cy: float, r: float, inizio: float, fine: float) -> str:
    """Percorso SVG di un arco da `inizio` a `fine` gradi, in senso orario."""
    x1, y1 = punto(cx, cy, r, inizio)
    x2, y2 = punto(cx, cy, r, fine)
    grande = 1 if (fine - inizio) % 360 > 180 else 0
    return f"M {x1:.3f} {y1:.3f} A {r:.3f} {r:.3f} 0 {grande} 1 {x2:.3f} {y2:.3f}"


def anello_segmenti(cx: float, cy: float, r: float, spessore: float, colori: list[str],
                    segmenti: int = 12, vuoto: float = 9.0, rotazione: float = 0.0,
                    coda: float = 0.35) -> str:
    """Anello a segmenti arrotondati (motivo ring-seg di tumas.it).

    La testa, piena e del primo colore della banda, sta a `rotazione` gradi; i
    segmenti che la seguono in senso antiorario sfumano verso l'ultimo colore e
    diventano trasparenti fino all'opacità `coda`. Girando in senso orario, la
    testa va avanti. `vuoto` è lo spazio visibile tra due segmenti, in gradi.
    """
    passo = 360 / segmenti
    sporgenza = math.degrees((spessore / 2) / r)      # le estremità arrotondate
    lunghezza = passo - vuoto - 2 * sporgenza
    parti = []
    for i in range(segmenti):
        t = i / (segmenti - 1)                        # 0 = coda, 1 = testa
        colore = sfumatura(colori, 1 - t)
        opacita = coda + (1 - coda) * t ** 0.9
        fine = rotazione - (segmenti - 1 - i) * passo
        if lunghezza > 0.05:
            parti.append(
                f'<path d="{arco(cx, cy, r, fine - lunghezza, fine)}" fill="none" '
                f'stroke="{colore}" stroke-width="{spessore:.3f}" stroke-linecap="round" '
                f'stroke-opacity="{opacita:.3f}"/>\n')
        else:
            x, y = punto(cx, cy, r, fine)
            parti.append(
                f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{spessore / 2:.3f}" fill="{colore}" '
                f'fill-opacity="{opacita:.3f}"/>\n')
    return "".join(parti)


def gradiente_radiale(id_: str, colore: str, cx: float, cy: float, r: float,
                      opacita: float) -> str:
    """Bagliore morbido, come negli sfondi di genera.py."""
    return (
        f'<radialGradient id="{id_}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" '
        f'gradientUnits="userSpaceOnUse">\n'
        f'  <stop offset="0" stop-color="{colore}" stop-opacity="{opacita:.3f}"/>\n'
        f'  <stop offset="0.55" stop-color="{colore}" stop-opacity="{opacita * 0.35:.3f}"/>\n'
        f'  <stop offset="1" stop-color="{colore}" stop-opacity="0"/>\n'
        f'</radialGradient>\n'
    )


def gradiente_lineare(id_: str, colori: list[str], x1: float, y1: float, x2: float,
                      y2: float) -> str:
    fermate = "".join(
        f'  <stop offset="{i / (len(colori) - 1):.3f}" stop-color="{c}"/>\n'
        for i, c in enumerate(colori))
    return (
        f'<linearGradient id="{id_}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'gradientUnits="userSpaceOnUse">\n{fermate}</linearGradient>\n'
    )


def alone(id_: str, colori: list[str], cx: float, cy: float, r: float,
          forza: float = 1.0) -> tuple[str, str]:
    """Disco sfumato dietro al logo, come l'ombra luminosa pulse-logo del sito."""
    interno, esterno = colori[0], colori[-1]
    defs = (
        f'<radialGradient id="{id_}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" '
        f'gradientUnits="userSpaceOnUse">\n'
        f'  <stop offset="0" stop-color="{interno}" stop-opacity="{0.30 * forza:.3f}"/>\n'
        f'  <stop offset="0.35" stop-color="{interno}" stop-opacity="{0.16 * forza:.3f}"/>\n'
        f'  <stop offset="0.68" stop-color="{esterno}" stop-opacity="{0.08 * forza:.3f}"/>\n'
        f'  <stop offset="1" stop-color="{esterno}" stop-opacity="0"/>\n'
        f'</radialGradient>\n'
    )
    return defs, f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="url(#{id_})"/>\n'


def filtro_neon(id_: str, colori: list[str], lato: float) -> str:
    """Bagliore attorno ai tratti del logo: vicino nel primo colore, largo nell'ultimo."""
    vicino, lontano = colori[0], colori[-1]
    return (
        f'<filter id="{id_}" x="-60%" y="-60%" width="220%" height="220%" '
        f'color-interpolation-filters="sRGB">\n'
        f'  <feGaussianBlur in="SourceAlpha" stdDeviation="{lato * 0.022:.2f}" result="s1"/>\n'
        f'  <feComponentTransfer in="s1" result="a1"><feFuncA type="linear" slope="1.8"/>'
        f'</feComponentTransfer>\n'
        f'  <feFlood flood-color="{vicino}" flood-opacity="0.8" result="c1"/>\n'
        f'  <feComposite in="c1" in2="a1" operator="in" result="g1"/>\n'
        f'  <feGaussianBlur in="SourceAlpha" stdDeviation="{lato * 0.075:.2f}" result="s2"/>\n'
        f'  <feComponentTransfer in="s2" result="a2"><feFuncA type="linear" slope="1.6"/>'
        f'</feComponentTransfer>\n'
        f'  <feFlood flood-color="{lontano}" flood-opacity="0.35" result="c2"/>\n'
        f'  <feComposite in="c2" in2="a2" operator="in" result="g2"/>\n'
        f'  <feMerge><feMergeNode in="g2"/><feMergeNode in="g1"/>'
        f'<feMergeNode in="SourceGraphic"/></feMerge>\n'
        f'</filter>\n'
    )


def filtro_tratti(id_: str, deviazione: float) -> str:
    """Leggero bagliore attorno a tratti colorati (per l'anello su fondo scuro)."""
    return (
        f'<filter id="{id_}" x="-30%" y="-30%" width="160%" height="160%" '
        f'color-interpolation-filters="sRGB">\n'
        f'  <feGaussianBlur in="SourceGraphic" stdDeviation="{deviazione:.2f}" result="b"/>\n'
        f'  <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>\n'
        f'</filter>\n'
    )


def logo(nome: str, cx: float, cy: float, lato: float, filtro: str | None = None) -> str:
    attributo = f' filter="url(#{filtro})"' if filtro else ""
    return (
        f'<image href="{nome}" x="{cx - lato / 2:.2f}" y="{cy - lato / 2:.2f}" '
        f'width="{lato:.2f}" height="{lato:.2f}" preserveAspectRatio="xMidYMid meet"'
        f'{attributo}/>\n'
    )


def orbite(cx: float, cy: float, id_gradiente: str, colori: list[str],
           orbite_: list[tuple[float, float, float, float]], scala: float = 1.0) -> str:
    """Archi concentrici sottili (spin-slow del sito) con una sfera in testa.

    Ogni orbita è (raggio, spessore, apertura in gradi, rotazione in gradi).
    """
    parti = []
    for n, (r, spessore, apertura, rotazione) in enumerate(orbite_):
        fine = rotazione + apertura
        parti.append(
            f'<path d="{arco(cx, cy, r, rotazione, fine)}" fill="none" '
            f'stroke="url(#{id_gradiente})" stroke-width="{spessore:.2f}" '
            f'stroke-linecap="round" stroke-opacity="0.85"/>\n')
        x, y = punto(cx, cy, r, fine)
        colore = sfumatura(colori, n / max(len(orbite_) - 1, 1))
        raggio_sfera = (spessore * 1.6 + 4) * scala
        parti.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{raggio_sfera * 2.6:.2f}" fill="{colore}" '
            f'fill-opacity="0.16"/>\n'
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{raggio_sfera:.2f}" fill="{colore}"/>\n')
    return "".join(parti)


def nastri(curve: list[str], id_gradiente: str, tratti: list[tuple[float, float]],
           riduzione: float) -> str:
    """Nastri curvi a più spessori, come negli sfondi di genera.py."""
    parti = []
    for i, d in enumerate(curve):
        for larghezza, opacita in tratti:
            parti.append(
                f'<path d="{d}" fill="none" stroke="url(#{id_gradiente})" '
                f'stroke-width="{max(larghezza - i * riduzione, 0.5):.2f}" '
                f'stroke-linecap="round" opacity="{opacita:.2f}"/>\n')
    return "".join(parti)


def fondo(larghezza: float, altezza: float, colore: str) -> str:
    return f'<rect width="{larghezza:g}" height="{altezza:g}" fill="{colore}"/>\n'


def bagliori(larghezza: float, altezza: float,
             elenco: list[tuple[str, str, float, float, float, float]]) -> tuple[str, str]:
    """Più bagliori radiali: (id, colore, cx, cy, r, opacità)."""
    defs = "".join(gradiente_radiale(*b) for b in elenco)
    corpo = "".join(
        f'<rect width="{larghezza:g}" height="{altezza:g}" fill="url(#{b[0]})"/>\n'
        for b in elenco)
    return defs, corpo


# --- Plymouth -----------------------------------------------------------------

def campo_passphrase(t: Tema) -> str:
    return (
        f'<rect x="1" y="1" width="{LARGHEZZA_CAMPO - 2}" height="{ALTEZZA_CAMPO - 2}" '
        f'rx="8" fill="{t.superficie_alta}" stroke="{t.accento}" stroke-width="2"/>\n'
    )


def pallino_passphrase(t: Tema) -> str:
    centro = LATO_PALLINO // 2
    return f'<circle cx="{centro}" cy="{centro}" r="{centro - 1}" fill="{t.accento}"/>\n'


def testo_plymouth(t: Tema) -> str:
    return f"""\
[Plymouth Theme]
Name={t.nome}
Description=Avvio di Tumas OS con il logo e l'anello di {t.sito}
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/{t.id}
ScriptFile=/usr/share/plymouth/themes/{t.id}/{t.id}.script
"""


def testo_script(t: Tema) -> str:
    sfondo = ", ".join(str(c / 255) for c in rgb(t.sfondo))
    testo = ", ".join(str(c / 255) for c in rgb(t.testo))
    fotogrammi = "\n".join(
        f'fotogrammi[{i}] = Image("throbber-{i + 1:04d}.png");'
        for i in range(FOTOGRAMMI_THROBBER))
    return f"""\
Window.SetBackgroundTopColor({sfondo});
Window.SetBackgroundBottomColor({sfondo});

fun x_centrata(immagine) {{
    return Math.Int((Window.GetWidth() - immagine.GetWidth()) / 2);
}}

fun immagine_testo(testo) {{
    return Image.Text(testo, {testo}, 1, "Public Sans 12");
}}

logo = Image("watermark.png");
watermark = Sprite(logo);
watermark.SetPosition(x_centrata(logo), Math.Int(Window.GetHeight() * 0.42 - logo.GetHeight() / 2), 0);

{fotogrammi}
centro_y = Window.GetHeight() * 0.72;
anello = Sprite(fotogrammi[0]);
anello_y = Math.Int(centro_y - fotogrammi[0].GetHeight() / 2);
anello.SetPosition(x_centrata(fotogrammi[0]), anello_y, 1);
aggiornamenti = 0;

fun aggiorna() {{
    if (in_dialogo) return;
    indice = Math.Int(aggiornamenti * {FOTOGRAMMI_THROBBER} / 100);
    anello.SetImage(fotogrammi[indice]);
    global.aggiornamenti = (aggiornamenti + 1) % 100;
}}

messaggio = Sprite();
testo_messaggio = "";
fun mostra_messaggio(testo) {{
    global.testo_messaggio = testo;
    if (testo != "") {{
        immagine = immagine_testo(testo);
        messaggio.SetImage(immagine);
        messaggio.SetPosition(x_centrata(immagine), anello_y + fotogrammi[0].GetHeight() + 8, 1);
    }}
    messaggio.SetOpacity(!in_dialogo && testo != "");
}}

campo = Image("entry.png");
riquadro = Sprite(campo);
campo_x = x_centrata(campo);
campo_y = Math.Int(centro_y - campo.GetHeight() / 2);
riquadro.SetPosition(campo_x, campo_y, 1);

etichetta = immagine_testo("Inserisci la passphrase per sbloccare il disco");
richiesta = Sprite(etichetta);
richiesta.SetPosition(x_centrata(etichetta), campo_y - etichetta.GetHeight() - 8, 1);

pallino = Image("bullet.png");
margine = 8;
capienza = Math.Int((campo.GetWidth() - 2 * margine) / pallino.GetWidth());
for (i = 0; i < capienza; i++) {{
    pallini[i] = Sprite(pallino);
    pallini[i].SetPosition(campo_x + margine + i * pallino.GetWidth(),
                           Math.Int(centro_y - pallino.GetHeight() / 2), 2);
}}

fun imposta_dialogo(attivo, numero_pallini) {{
    global.in_dialogo = attivo;
    anello.SetOpacity(!attivo);
    messaggio.SetOpacity(!attivo && testo_messaggio != "");
    richiesta.SetOpacity(attivo);
    riquadro.SetOpacity(attivo);
    for (i = 0; i < capienza; i++) {{
        pallini[i].SetOpacity(i < numero_pallini);
    }}
}}

fun mostra_password(prompt, bullets) {{
    imposta_dialogo(1, bullets);
}}

fun mostra_normale() {{
    imposta_dialogo(0, 0);
}}

mostra_normale();
Plymouth.SetDisplayNormalFunction(mostra_normale);
Plymouth.SetDisplayPasswordFunction(mostra_password);
Plymouth.SetMessageFunction(mostra_messaggio);
Plymouth.SetRefreshFunction(aggiorna);
"""


def genera_plymouth(t: Tema, p: Pittore, cartella: Path) -> None:
    lato = LATO_WATERMARK
    c = lato / 2
    lato_logo = lato * 0.56
    defs_alone, corpo_alone = alone("alone", t.bagliore, c, c, lato * 0.48)
    p.png(documento(lato, lato, defs_alone + filtro_neon("neon", t.bagliore, lato_logo),
                    corpo_alone + logo(t.logo, c, c, lato_logo, "neon")),
          cartella / "watermark.png", lato, lato)

    l = LATO_THROBBER
    for n in range(FOTOGRAMMI_THROBBER):
        rotazione = n * 360 / FOTOGRAMMI_THROBBER
        corpo = ('<g filter="url(#luce)">\n'
                 + anello_segmenti(l / 2, l / 2, l * 0.39, l * 0.085, t.anello,
                                   vuoto=8, rotazione=rotazione)
                 + '</g>\n')
        p.png(documento(l, l, filtro_tratti("luce", l * 0.025), corpo),
              cartella / f"throbber-{n + 1:04d}.png", l, l)

    p.png(documento(LARGHEZZA_CAMPO, ALTEZZA_CAMPO, "", campo_passphrase(t)),
          cartella / "entry.png", LARGHEZZA_CAMPO, ALTEZZA_CAMPO)
    p.png(documento(LATO_PALLINO, LATO_PALLINO, "", pallino_passphrase(t)),
          cartella / "bullet.png", LATO_PALLINO, LATO_PALLINO)

    (cartella / f"{t.id}.plymouth").write_text(testo_plymouth(t), encoding="utf-8", newline="\n")
    (cartella / f"{t.id}.script").write_text(testo_script(t), encoding="utf-8", newline="\n")


# --- Splash di Plasma ---------------------------------------------------------

SPLASH_QML = """\
/*
    SPDX-FileCopyrightText: 2014 Marco Martin <mart@kde.org>
    SPDX-FileCopyrightText: 2026 Tumas Development

    SPDX-License-Identifier: GPL-2.0-or-later

    Splash di Tumas OS (tema @NOME@), adattato dallo splash Breeze di
    plasma-workspace: logo e anello di @SITO@, senza scritte né loghi KDE.
    Generato da tumas-artwork/scripts/genera-sistema.py: non modificarlo a mano.
*/

import QtQuick
import org.kde.kirigami as Kirigami

Rectangle {
    id: root
    color: "@SFONDO@"

    property int stage

    onStageChanged: {
        if (stage == 2) {
            introAnimation.running = true;
        } else if (stage == 5) {
            introAnimation.target = busyIndicator;
            introAnimation.from = 1;
            introAnimation.to = 0;
            introAnimation.running = true;
        }
    }

    Item {
        id: content
        anchors.fill: parent
        opacity: 0

        Image {
            id: logo
            // Il PNG comprende l'alone attorno al logo.
            readonly property real size: Kirigami.Units.gridUnit * 13

            anchors.centerIn: parent

            asynchronous: true
            source: "images/logo.png"
            smooth: true

            sourceSize.width: size
            sourceSize.height: size
        }

        Image {
            id: busyIndicator
            // A metà dello spazio tra il logo e il bordo in basso, come in Breeze.
            y: parent.height - (parent.height - logo.y) / 2 - height/2
            anchors.horizontalCenter: parent.horizontalCenter
            asynchronous: true
            source: "images/anello.svg"
            sourceSize.height: Kirigami.Units.gridUnit * 2.5
            sourceSize.width: Kirigami.Units.gridUnit * 2.5
            RotationAnimator on rotation {
                from: 0
                to: 360
                // Un giro ogni 2 secondi, come il throbber di Plymouth.
                duration: 2000
                loops: Animation.Infinite
                // Nessuna animazione se l'utente le ha disattivate.
                running: Kirigami.Units.longDuration > 1
            }
        }
    }

    OpacityAnimator {
        id: introAnimation
        running: false
        target: content
        from: 0
        to: 1
        duration: Kirigami.Units.veryLongDuration * 2
        easing.type: Easing.InOutQuad
    }
}
"""


def genera_splash(t: Tema, p: Pittore, cartella: Path) -> None:
    immagini = cartella / "images"
    lato = 512
    c = lato / 2
    lato_logo = lato * 0.62
    defs_alone, corpo_alone = alone("alone", t.bagliore, c, c, lato * 0.49)
    p.png(documento(lato, lato, defs_alone + filtro_neon("neon", t.bagliore, lato_logo),
                    corpo_alone + logo(t.logo, c, c, lato_logo, "neon")),
          immagini / "logo.png", lato, lato)

    # SVG vettoriale per QtSvg: solo tracciati, niente filtri.
    (immagini / "anello.svg").write_text(
        documento(128, 128, "", anello_segmenti(64, 64, 50, 11, t.anello, vuoto=8)),
        encoding="utf-8", newline="\n")

    qml = (SPLASH_QML.replace("@SFONDO@", t.sfondo).replace("@NOME@", t.nome)
           .replace("@SITO@", t.sito))
    (cartella / "Splash.qml").write_text(qml, encoding="utf-8", newline="\n")


# --- Plasma Setup -------------------------------------------------------------

def genera_plasma_setup(t: Tema, p: Pittore, cartella: Path) -> None:
    larghezza, altezza = 1000, 668          # stesse proporzioni dell'immagine originale
    cx, cy = larghezza / 2, altezza / 2
    lato_logo = 250
    # Plasma Setup può essere chiaro o scuro (lo sceglie l'utente): niente neon,
    # che su fondo chiaro sembra sfocato, e un alone leggero.
    defs_alone, corpo_alone = alone("alone", t.bagliore, cx, cy, 330, forza=0.6)
    defs = (defs_alone
            + gradiente_lineare("banda", t.anello, cx - 300, cy - 300, cx + 300, cy + 300))
    corpo = (corpo_alone
             + orbite(cx, cy, "banda", t.anello,
                      [(185, 4.0, 250, -40), (232, 3.0, 170, 150), (278, 2.0, 100, 260)])
             + logo(t.logo, cx, cy, lato_logo))
    p.png(documento(larghezza, altezza, defs, corpo),
          cartella / "tumas-benvenuto.png", larghezza, altezza)


# --- Avatar -------------------------------------------------------------------

def genera_avatar(t: Tema, p: Pittore, cartella: Path) -> list[str]:
    l = LATO_AVATAR
    c = l / 2
    disegni: dict[str, tuple[str, str]] = {}

    defs_alone, corpo_alone = alone("alone", t.bagliore, c, c, l * 0.5, forza=1.4)
    lato_logo = l * 0.58
    disegni["Logo"] = (
        defs_alone + filtro_neon("neon", t.bagliore, lato_logo),
        fondo(l, l, t.sfondo) + corpo_alone + logo(t.logo, c, c, lato_logo, "neon"))

    defs_b, corpo_b = bagliori(l, l, [("b1", t.anello[-1], c, c, l * 0.45, 0.30)])
    disegni["Anello"] = (
        defs_b,
        fondo(l, l, t.sfondo) + corpo_b
        + anello_segmenti(c, c, l * 0.33, l * 0.07, t.anello, vuoto=10, rotazione=45))

    defs_b, corpo_b = bagliori(l, l, [("b1", t.anello[0], c, c, l * 0.30, 0.55)])
    disegni["Orbite"] = (
        defs_b + gradiente_lineare("banda", t.anello, 0, 0, l, l),
        fondo(l, l, t.sfondo) + corpo_b
        + orbite(c, c, "banda", t.anello,
                 [(l * 0.20, 9, 280, 200), (l * 0.30, 7, 210, 20), (l * 0.40, 5, 140, 120)],
                 scala=1.3))

    curve = [
        f"M -40 {l * 0.70:.0f} C {l * 0.25:.0f} {l * 0.45:.0f}, {l * 0.55:.0f} {l * 0.95:.0f}, "
        f"{l + 40:.0f} {l * 0.55:.0f}",
        f"M -40 {l * 0.80:.0f} C {l * 0.28:.0f} {l * 0.58:.0f}, {l * 0.58:.0f} {l * 1.05:.0f}, "
        f"{l + 40:.0f} {l * 0.68:.0f}",
        f"M -40 {l * 0.60:.0f} C {l * 0.22:.0f} {l * 0.32:.0f}, {l * 0.52:.0f} {l * 0.85:.0f}, "
        f"{l + 40:.0f} {l * 0.42:.0f}",
    ]
    defs_b, corpo_b = bagliori(l, l, [
        ("b1", t.anello[0], l * 0.20, l * 0.15, l * 0.60, 0.50),
        ("b2", t.anello[-1], l * 0.85, l * 0.30, l * 0.55, 0.45)])
    disegni["Nastri"] = (
        defs_b + gradiente_lineare("banda", t.anello, 0, 0, l, 0),
        fondo(l, l, t.sfondo) + corpo_b
        + nastri(curve, "banda", [(40, 0.07), (20, 0.12), (6, 0.85)], 1.5))

    defs_b, corpo_b = bagliori(l, l, [
        ("b1", t.anello[0], l * 0.32, l * 0.34, l * 0.62, 0.85),
        ("b2", t.anello[1], l * 0.70, l * 0.55, l * 0.55, 0.75),
        ("b3", t.anello[-1], l * 0.45, l * 0.82, l * 0.50, 0.75)])
    disegni["Bagliore"] = (defs_b, fondo(l, l, t.sfondo) + corpo_b)

    disegni["Sfumatura"] = (
        gradiente_lineare("pulsanti", t.pulsanti, 0, 0, l, l),
        f'<rect width="{l}" height="{l}" fill="url(#pulsanti)"/>\n'
        + anello_segmenti(c, c, l * 0.30, l * 0.055, [t.testo, t.testo], vuoto=12,
                          rotazione=-30, coda=0.25))

    nomi = []
    for disegno, (defs, corpo) in disegni.items():
        nome = f"{t.prefisso_avatar} {disegno}"
        p.png(documento(l, l, defs, corpo), cartella / f"{nome}.png", l, l)
        nomi.append(nome)
    return nomi


# --- Anaconda -----------------------------------------------------------------

FEDORA_CSS = """\
/* Grafica di Anaconda per Tumas OS (tema @NOME@).
 * Generata da tumas-artwork/scripts/genera-sistema.py: non modificarla a mano.
 * Prende il posto di /usr/share/anaconda/pixmaps/fedora.css, il foglio di stile
 * indicato da custom_stylesheet nel profilo "fedora" dell'installatore. */

@define-color tumas @COLORE@;

.logo-sidebar {
    background-image: url('/usr/share/anaconda/pixmaps/sidebar-bg.png');
    background-color: @tumas;
    background-repeat: no-repeat;
    background-size: cover;
    background-position: center top;
}

.logo {
    background-image: url('/usr/share/anaconda/pixmaps/sidebar-logo.png');
    background-position: 50% 20px;
    background-repeat: no-repeat;
    background-color: transparent;
}

.product-logo {
    background-image: none;
    background-color: transparent;
}

AnacondaSpokeWindow #nav-box {
    background-color: @tumas;
    background-image: url('/usr/share/anaconda/pixmaps/topbar-bg.png');
    background-repeat: no-repeat;
    background-size: cover;
    background-position: center bottom;
    color: white;
}
"""


def genera_anaconda(t: Tema, p: Pittore, cartella: Path) -> None:
    # Barra laterale delle schermate principali (406×767, come l'originale).
    w, h = 406, 767
    defs_b, corpo_b = bagliori(w, h, [
        ("b1", t.anello[0], 40, 300, 380, 0.40),
        ("b2", t.anello[1], 400, 520, 340, 0.30),
        ("b3", t.anello[-1], 120, 760, 420, 0.38)])
    curve = [
        "M -60 690 C 90 560, 200 760, 470 540",
        "M -60 740 C 100 620, 230 820, 470 610",
        "M -60 640 C 80 500, 180 700, 470 470",
    ]
    defs = (gradiente_lineare("verticale", [t.superficie_alta, t.sfondo], 0, 0, 0, h)
            + defs_b + gradiente_lineare("banda", t.anello, 0, h, w, h * 0.6))
    corpo = (f'<rect width="{w}" height="{h}" fill="url(#verticale)"/>\n' + corpo_b
             + nastri(curve, "banda", [(34, 0.06), (16, 0.10), (4, 0.55)], 1.0))
    p.png(documento(w, h, defs, corpo), cartella / "sidebar-bg.png", w, h)

    # Logo in cima alla barra laterale (150×69) e piccolo logo d'intestazione (119×36).
    p.png(documento(150, 69, "", logo(t.logo, 75, 34.5, 60)), cartella / "sidebar-logo.png",
          150, 69)
    p.png(documento(119, 36, "", logo(t.logo, 59.5, 18, 32)),
          cartella / "anaconda_header.png", 119, 36)

    # Barra in alto nelle pagine di dettaglio (1040×132), con la banda sfumata in basso.
    w, h = 1040, 132
    defs_b, corpo_b = bagliori(w, h, [
        ("b1", t.anello[0], 120, 0, 320, 0.35),
        ("b2", t.anello[1], 520, 66, 280, 0.18),
        ("b3", t.anello[-1], 930, 132, 340, 0.30)])
    curve = [
        "M -40 110 C 260 40, 520 150, 1080 50",
        "M -40 125 C 280 60, 560 165, 1080 72",
    ]
    defs = (gradiente_lineare("orizzontale", [t.sfondo, t.superficie_alta, t.sfondo],
                              0, 0, w, 0)
            + defs_b + gradiente_lineare("banda", t.anello, 0, 0, w, 0))
    corpo = (f'<rect width="{w}" height="{h}" fill="url(#orizzontale)"/>\n' + corpo_b
             + nastri(curve, "banda", [(18, 0.07), (3, 0.40)], 0.5)
             + f'<rect y="{h - 4}" width="{w}" height="4" fill="url(#banda)"/>\n')
    p.png(documento(w, h, defs, corpo), cartella / "topbar-bg.png", w, h)

    css = FEDORA_CSS.replace("@NOME@", t.nome).replace("@COLORE@", t.superficie_alta)
    (cartella / "fedora.css").write_text(css, encoding="utf-8", newline="\n")


# --- Principale ---------------------------------------------------------------

def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    if shutil.which("rsvg-convert") is None:
        print("Manca rsvg-convert (pacchetto librsvg2-tools).", file=sys.stderr)
        return 1
    radice, uscita = Path(sys.argv[1]), Path(sys.argv[2])
    temi_da_generare = []
    id_temi: dict[str, Path] = {}
    prefissi_avatar: dict[str, Tema] = {}

    for percorso in sorted((radice / "palettes").glob("*.toml")):
        with percorso.open("rb") as f:
            palette = tomllib.load(f)
        if "sistema" not in palette:
            continue
        logo_originale = radice / palette["logo"]
        if not logo_originale.is_file():
            raise SystemExit(f"{percorso.name}: logo {palette['logo']} non trovato")
        try:
            temi_palette = leggi_temi(palette, percorso, "logo" + logo_originale.suffix)
        except ValueError as errore:
            print(errore, file=sys.stderr)
            return 1
        for tema in temi_palette:
            if tema.id in id_temi:
                print(f"Id di tema duplicato {tema.id!r} in {id_temi[tema.id].name} "
                      f"e {percorso.name}", file=sys.stderr)
                return 1
            # A parità di prefisso coincidono tutti i nomi degli avatar.
            precedente = prefissi_avatar.get(tema.prefisso_avatar)
            if precedente is not None:
                print(f"Nomi di avatar duplicati (prefisso {tema.prefisso_avatar!r}) per i temi "
                      f"{precedente.nome!r} ({precedente.id}) e {tema.nome!r} ({tema.id})",
                      file=sys.stderr)
                return 1
            id_temi[tema.id] = percorso
            prefissi_avatar[tema.prefisso_avatar] = tema
            temi_da_generare.append((tema, logo_originale))

    temi = []
    for tema, logo_originale in temi_da_generare:
        cartella = uscita / "sistema" / tema.id
        if cartella.exists():
            shutil.rmtree(cartella)

        with tempfile.TemporaryDirectory(prefix="tumas-sistema-") as lavoro:
            # rsvg-convert carica le immagini esterne solo dalla cartella dell'SVG.
            shutil.copyfile(logo_originale, Path(lavoro) / tema.logo)
            pittore = Pittore(Path(lavoro))
            genera_plymouth(tema, pittore, cartella / "plymouth")
            genera_splash(tema, pittore, cartella / "splash")
            genera_plasma_setup(tema, pittore, cartella / "plasma-setup")
            avatar = genera_avatar(tema, pittore, cartella / "avatar")
            genera_anaconda(tema, pittore, cartella / "anaconda")

        temi.append({"id": tema.id, "nome": tema.nome, "variante": tema.variante,
                     "plymouth": tema.id, "avatar": avatar})
        print(f"Generata la grafica di sistema {tema.nome} ({pittore.contatore} immagini)")

    if not temi:
        print("Nessuna palette ha tabelle [[sistema]].", file=sys.stderr)
        return 1
    (uscita / "sistema" / "temi.json").write_text(
        json.dumps(temi, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
