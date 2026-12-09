"""Test di Konsole, KDE, sfondi, dati delle palette e main, inclusi palettes.json e metadata.json.

I confronti preservano i byte dei file e verificano che le terminazioni siano LF
(scrittura con newline="\\n", pensata anche per Windows).
"""

import configparser
import importlib.util
import io
import json
import math
import re
import runpy
import subprocess
import sys
import tempfile
import tomllib
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RADICE = Path(__file__).resolve().parent.parent
PERCORSO_GENERA = RADICE / "scripts" / "genera.py"
SPECIFICA = importlib.util.spec_from_file_location("genera", PERCORSO_GENERA)
genera = importlib.util.module_from_spec(SPECIFICA)
valore_precedente = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    SPECIFICA.loader.exec_module(genera)
finally:
    sys.dont_write_bytecode = valore_precedente

PALETTE = [
    tomllib.loads(percorso.read_text(encoding="utf-8"))
    for percorso in sorted((RADICE / "palettes").glob("*.toml"))
]
VARIANTI = ("chiaro", "scuro")
NOMI_VARIANTE = {"chiaro": "Chiaro", "scuro": "Scuro"}
NOMI_ANSI = ("nero", "rosso", "verde", "giallo", "blu", "magenta", "ciano", "bianco")
CARTELLE_IMMAGINI = {"chiaro": "images", "scuro": "images_dark"}


def varianti_presenti(palette):
    return [variante for variante in VARIANTI if variante in palette]


CASI_PALETTE = [
    (palette, variante)
    for palette in PALETTE
    for variante in varianti_presenti(palette)
]
NOMI_SFONDI = ("3840x2160.svg", "5120x2880.jxl.svg", "1440x2960.jxl.svg")
SPAZIO_NOMI_SVG = "{http://www.w3.org/2000/svg}"


def nome_senza_spazi(palette):
    return palette["nome"].replace(" ", "")


def dimensioni_dal_nome(nome):
    if not isinstance(nome, str):
        raise AssertionError(f"Il nome dello sfondo deve essere una stringa: {nome!r}")
    corrispondenza = re.fullmatch(r"(\d+)x(\d+)(\.jxl)?\.svg", nome)
    if corrispondenza is None:
        raise AssertionError(f"Nome dello sfondo non valido: {nome!r}, atteso LxH[.jxl].svg")
    return corrispondenza.group(1, 2)


def leggi_schema(testo):
    schema = configparser.ConfigParser(interpolation=None)
    schema.optionxform = str
    schema.read_string(testo)
    return schema


def luminanza(colore):
    """Calcola la luminanza relativa a partire dai canali sRGB dello schema."""
    canali = [int(canale) / 255 for canale in colore.split(",")]
    rosso, verde, blu = [
        canale / 12.92 if canale <= 0.04045 else ((canale + 0.055) / 1.055) ** 2.4
        for canale in canali
    ]
    return 0.2126 * rosso + 0.7152 * verde + 0.0722 * blu


class TestPalette(unittest.TestCase):
    def test_casi_palette_non_vuoti(self):
        self.assertTrue(CASI_PALETTE)

    def test_dati_delle_palette(self):
        varianti = set(VARIANTI)
        self.assertEqual(varianti, set(NOMI_VARIANTE))
        self.assertEqual(varianti, set(CARTELLE_IMMAGINI))
        self.assertTrue(PALETTE)
        for palette in PALETTE:
            with self.subTest(palette=palette["id"]):
                presenti = varianti_presenti(palette)
                self.assertTrue(presenti)
                self.assertIsInstance(palette.get("predefinita", False), bool)
                sottotabelle = {
                    chiave for chiave, valore in palette.items() if isinstance(valore, dict)
                } - {"marchio", "sistema"}
                self.assertLessEqual(sottotabelle, varianti)
                self.assertIn(palette.get("variante_predefinita"), presenti)
        self.assertEqual(
            [palette["id"] for palette in PALETTE if palette.get("predefinita") is True],
            ["tumas-it"],
        )


class TestColori(unittest.TestCase):
    def test_kde_converte_esadecimale_in_decimale(self):
        self.assertEqual(genera.kde("#0A141E"), "10,20,30")

    def test_mescola_con_quote_note(self):
        casi = (
            ("#102030", "#50A0F0", 0, "#102030"),
            ("#000000", "#FFFFFF", 0.5, "#808080"),
            ("#102030", "#50A0F0", 0.25, "#204060"),
            ("#102030", "#50A0F0", 1, "#50A0F0"),
        )
        for primo, secondo, quota, atteso in casi:
            with self.subTest(primo=primo, secondo=secondo, quota=quota):
                self.assertEqual(genera.mescola(primo, secondo, quota), atteso)


class TestKonsole(unittest.TestCase):
    def palette_di_prova(self):
        return {
            "nome": "Palette di prova",
            "scuro": {
                "sfondo": "#101010",
                "superficie": "#181818",
                "superficie_alta": "#202020",
                "testo": "#F0F0F0",
                "testo_secondario": "#C0C0C0",
                "testo_debole": "#909090",
                "errore": "#C83030",
                "successo": "#30C830",
                "avviso": "#C8C830",
                "terziario": "#3030C8",
                "secondario": "#C830C8",
                "accento": "#30C8C8",
            },
        }

    def test_schema_senza_tabelle_ansi_identico_al_precedente(self):
        # Valori e ordine delle sezioni prodotti prima dell'estrazione di colori_konsole.
        sezioni = (
            ("Background", "16,16,16"),
            ("BackgroundFaint", "16,16,16"),
            ("BackgroundIntense", "24,24,24"),
            ("Color0", "32,32,32"),
            ("Color0Faint", "26,26,26"),
            ("Color0Intense", "144,144,144"),
            ("Color1", "200,48,48"),
            ("Color1Faint", "136,37,37"),
            ("Color1Intense", "214,100,100"),
            ("Color2", "48,200,48"),
            ("Color2Faint", "37,136,37"),
            ("Color2Intense", "100,214,100"),
            ("Color3", "200,200,48"),
            ("Color3Faint", "136,136,37"),
            ("Color3Intense", "214,214,100"),
            ("Color4", "48,48,200"),
            ("Color4Faint", "37,37,136"),
            ("Color4Intense", "100,100,214"),
            ("Color5", "200,48,200"),
            ("Color5Faint", "136,37,136"),
            ("Color5Intense", "214,100,214"),
            ("Color6", "48,200,200"),
            ("Color6Faint", "37,136,136"),
            ("Color6Intense", "100,214,214"),
            ("Color7", "192,192,192"),
            ("Color7Faint", "130,130,130"),
            ("Color7Intense", "248,248,248"),
            ("Foreground", "240,240,240"),
            ("ForegroundFaint", "162,162,162"),
            ("ForegroundIntense", "248,248,248"),
        )
        atteso = (
            "# Schema colori Palette di prova scuro per Konsole, generato da\n"
            "# tumas-artwork/scripts/genera.py: non modificarlo a mano.\n\n"
            + "".join(f"[{nome}]\nColor={colore}\n\n" for nome, colore in sezioni)
            + "[General]\nBlur=false\nColorRandomization=false\n"
            "Description=Palette di prova Scuro\nOpacity=1\nWallpaper=\n"
        )
        palette = self.palette_di_prova()
        self.assertEqual(genera.schema_konsole(palette, "scuro", palette["scuro"]), atteso)

    def test_sezioni_e_formato_dello_schema(self):
        sezioni_colore = {
            f"{voce}{suffisso}"
            for voce in ("Background", "Foreground", *(f"Color{i}" for i in range(8)))
            for suffisso in ("", "Faint", "Intense")
        }
        for palette, variante in CASI_PALETTE:
            with self.subTest(palette=palette["id"], variante=variante):
                testo = genera.schema_konsole(palette, variante, palette[variante])
                self.assertTrue(testo.startswith("#"))
                self.assertTrue(testo.endswith("\n"))
                schema = leggi_schema(testo)
                self.assertEqual(set(schema.sections()), sezioni_colore | {"General"})
                self.assertEqual(schema.sections()[-1], "General")
                for sezione in sorted(sezioni_colore):
                    with self.subTest(sezione=sezione):
                        self.assertEqual(set(schema[sezione]), {"Color"})
                        colore = schema[sezione]["Color"]
                        self.assertRegex(colore, r"\A[0-9]+,[0-9]+,[0-9]+\Z")
                        for canale in colore.split(","):
                            self.assertIn(int(canale), range(256))
                self.assertEqual(dict(schema["General"]), {
                    "Description": f"{palette['nome']} {NOMI_VARIANTE[variante]}",
                    "Opacity": "1",
                    "Blur": "false",
                    "ColorRandomization": "false",
                    "Wallpaper": "",
                })

    def test_colori_ansi_dalle_tabelle_e_dai_ruoli_della_palette(self):
        for palette, variante in CASI_PALETTE:
            with self.subTest(palette=palette["id"], variante=variante):
                colori = palette[variante]
                schema = leggi_schema(genera.schema_konsole(palette, variante, colori))
                scuro = variante == "scuro"
                ruoli_ansi = (
                    "superficie_alta" if scuro else "testo",
                    "errore", "successo", "avviso", "terziario", "secondario", "accento",
                    "testo_secondario" if scuro else "superficie_alta",
                )
                attesi = {
                    "Background": colori["sfondo"],
                    "BackgroundFaint": colori["sfondo"],
                    "BackgroundIntense": colori["superficie"],
                    "Foreground": colori["testo"],
                    "ForegroundFaint": genera.mescola(colori["testo"], colori["sfondo"], 0.35),
                    "ForegroundIntense": genera.mescola(
                        colori["testo"], "#FFFFFF" if scuro else "#000000", 0.5
                    ),
                    "Color0Intense": colori["testo_debole"],
                    "Color7Intense": (
                        genera.mescola(colori["testo"], "#FFFFFF", 0.5)
                        if scuro else colori["superficie"]
                    ),
                }
                for indice, (nome, ruolo) in enumerate(zip(NOMI_ANSI, ruoli_ansi)):
                    colore = colori.get("ansi", {}).get(nome, colori[ruolo])
                    attesi[f"Color{indice}"] = colore
                    attesi[f"Color{indice}Faint"] = genera.mescola(colore, colori["sfondo"], 0.35)
                    if 1 <= indice <= 6:
                        destinazione = "#FFFFFF" if scuro else colori["testo"]
                        attesi[f"Color{indice}Intense"] = genera.mescola(colore, destinazione, 0.25)
                    if nome in colori.get("ansi_intensi", {}):
                        attesi[f"Color{indice}Intense"] = colori["ansi_intensi"][nome]
                for sezione, atteso in attesi.items():
                    with self.subTest(sezione=sezione):
                        self.assertEqual(schema[sezione]["Color"], genera.kde(atteso))

    def test_tabella_ansi_parziale(self):
        palette = self.palette_di_prova()
        colori = palette["scuro"]
        atteso = leggi_schema(genera.schema_konsole(palette, "scuro", colori))
        colori["ansi"] = {"nero": "#203040", "rosso": "#123abc"}
        atteso["Color0"]["Color"] = genera.kde("#203040")
        atteso["Color0Faint"]["Color"] = genera.kde(genera.mescola("#203040", colori["sfondo"], 0.35))
        atteso["Color1"]["Color"] = genera.kde("#123abc")
        atteso["Color1Faint"]["Color"] = genera.kde(genera.mescola("#123abc", colori["sfondo"], 0.35))
        atteso["Color1Intense"]["Color"] = genera.kde(genera.mescola("#123abc", "#FFFFFF", 0.25))
        schema = leggi_schema(genera.schema_konsole(palette, "scuro", colori))
        self.assertEqual(schema, atteso)

    def test_tabella_ansi_intensi_parziale(self):
        palette = self.palette_di_prova()
        colori = palette["scuro"]
        atteso = leggi_schema(genera.schema_konsole(palette, "scuro", colori))
        colori["ansi_intensi"] = {"verde": "#008080"}
        atteso["Color2Intense"]["Color"] = genera.kde("#008080")
        schema = leggi_schema(genera.schema_konsole(palette, "scuro", colori))
        self.assertEqual(schema, atteso)

    def test_tabelle_ansi_di_solarized(self):
        palette = next(palette for palette in PALETTE if palette["id"] == "solarized")
        for variante in VARIANTI:
            colori = palette[variante]
            schema = leggi_schema(genera.schema_konsole(palette, variante, colori))
            for tabella, suffisso in (("ansi", ""), ("ansi_intensi", "Intense")):
                for indice, nome in enumerate(NOMI_ANSI):
                    with self.subTest(variante=variante, tabella=tabella, nome=nome):
                        self.assertEqual(
                            schema[f"Color{indice}{suffisso}"]["Color"],
                            genera.kde(colori[tabella][nome]),
                        )

    def test_colori_ansi_uguali(self):
        palette = self.palette_di_prova()
        colori = palette["scuro"]
        colori["avviso"] = "#FFB020"
        messaggio = re.escape("Palette di prova scuro: colori ANSI uguali: giallo e magenta (#FFB020)")
        for secondo in ("#FFB020", "#ffb020"):
            with self.subTest(secondario=secondo):
                variante_con_doppione = dict(colori, secondario=secondo)
                with self.assertRaisesRegex(ValueError, messaggio):
                    genera.schema_konsole(palette, "scuro", variante_con_doppione)

        colori["ansi"] = {"magenta": "#ffb020"}
        with self.assertRaisesRegex(ValueError, messaggio):
            genera.schema_konsole(palette, "scuro", colori)

    def test_tabelle_ansi_non_valide(self):
        for tabella in ("ansi", "ansi_intensi"):
            palette = self.palette_di_prova()
            colori = palette["scuro"]
            contesto = re.escape(f"Palette di prova scuro [scuro.{tabella}]")
            casi = (
                ({"viola": "#123ABC"}, "chiave ANSI sconosciuta 'viola'"),
                ({"blu": "#123"}, "colore non valido per 'blu'.*atteso #RRGGBB"),
                ({"blu": "#123ABG"}, "colore non valido per 'blu'.*atteso #RRGGBB"),
                ({"blu": 123456}, "colore non valido per 'blu'.*atteso #RRGGBB"),
                ("#123ABC", "attesa una tabella di colori ANSI"),
            )
            for valore, messaggio in casi:
                with self.subTest(tabella=tabella, valore=valore):
                    colori[tabella] = valore
                    with self.assertRaisesRegex(ValueError, f"{contesto}: {messaggio}"):
                        genera.schema_konsole(palette, "scuro", colori)

    def test_colori_ansi_distinti_nelle_palette_reali(self):
        for palette, variante in CASI_PALETTE:
            with self.subTest(palette=palette["id"], variante=variante):
                schema = leggi_schema(genera.schema_konsole(palette, variante, palette[variante]))
                self.assertEqual(len({schema[f"Color{i}"]["Color"] for i in range(8)}), 8)

    def test_luminanza_del_testo_rispetto_allo_sfondo(self):
        for palette, variante in CASI_PALETTE:
            with self.subTest(palette=palette["id"], variante=variante):
                schema = leggi_schema(
                    genera.schema_konsole(palette, variante, palette[variante])
                )
                testo = luminanza(schema["Foreground"]["Color"])
                sfondo = luminanza(schema["Background"]["Color"])
                if variante == "scuro":
                    self.assertGreater(testo, sfondo)
                else:
                    self.assertLess(testo, sfondo)


class VerificheSVG:
    def controlla_assenza_transform(self, radice_svg):
        for elemento in radice_svg.iter():
            self.assertNotIn("transform", elemento.attrib, msg=f"transform su {elemento.tag}")
            self.assertNotRegex(
                elemento.get("style", ""), r"(?i)(?:^|;)\s*transform\s*:",
                msg=f"transform nello style di {elemento.tag}",
            )

    def controlla_href_logo(self, radice_svg, immagini, nome_logo):
        self.assertEqual(len(immagini), 1)
        logo = immagini[0]
        self.assertIn(logo, radice_svg, msg="Il logo deve essere figlio diretto della radice SVG")
        chiavi = ("href", "{http://www.w3.org/1999/xlink}href")
        riferimenti = [logo.attrib[chiave] for chiave in chiavi if chiave in logo.attrib]
        self.assertEqual(riferimenti, [nome_logo])
        return logo


class TestSfondi(VerificheSVG, unittest.TestCase):
    def controlla_viewbox(self, vista, riquadro, *, tolleranza_relativa=0):
        coordinate = re.split(r"[\s,]+", vista.strip())
        self.assertEqual(len(coordinate), 4)
        for numero, atteso in zip(coordinate, riquadro):
            self.assertTrue(math.isclose(float(numero), atteso, rel_tol=tolleranza_relativa,
                                         abs_tol=1e-9), msg=f"viewBox: {numero} invece di {atteso}")

    def test_larghezza_del_taglio_verticale(self):
        self.assertAlmostEqual(genera.TAGLIO_VERTICALE, 2160 * 1440 / 2960, delta=1e-9)

    def test_formati_e_riquadri_degli_sfondi(self):
        self.assertIsInstance(genera.FORMATI_SFONDO, tuple)
        self.assertCountEqual(
            [nome for nome, _, _, _ in genera.FORMATI_SFONDO],
            NOMI_SFONDI,
        )
        for nome, larghezza, altezza, riquadro in genera.FORMATI_SFONDO:
            with self.subTest(formato=nome):
                larghezza_file, altezza_file = map(int, dimensioni_dal_nome(nome))
                self.assertIs(type(larghezza), int)
                self.assertIs(type(altezza), int)
                self.assertEqual((larghezza, altezza), (larghezza_file, altezza_file))
                rapporto = larghezza_file / altezza_file
                if rapporto <= 3840 / 2160:
                    larghezza_taglio = 2160 * rapporto
                    atteso = ((3840 - larghezza_taglio) / 2, 0, larghezza_taglio, 2160)
                else:
                    altezza_taglio = 3840 / rapporto
                    atteso = (0, (2160 - altezza_taglio) / 2, 3840, altezza_taglio)
                self.assertEqual(len(riquadro), 4)
                for coordinata, ottenuto, valore in zip(("x", "y", "w", "h"), riquadro, atteso):
                    self.assertAlmostEqual(ottenuto, valore, delta=1e-9, msg=coordinata)

    def test_svg_con_dimensioni_riquadro_sfondo_e_logo(self):
        for palette, variante in CASI_PALETTE:
            colori = palette[variante]
            for nome, larghezza, altezza, riquadro in genera.FORMATI_SFONDO:
                for nome_logo in ("logo.png", None):
                    with self.subTest(palette=palette["id"], variante=variante,
                                      formato=nome, logo=nome_logo):
                        radice_svg = ET.fromstring(genera.sfondo_svg(
                            palette, variante, colori, nome_logo, larghezza, altezza, riquadro
                        ))
                        with self.subTest(gruppo="radice"):
                            larghezza_file, altezza_file = dimensioni_dal_nome(nome)
                            self.assertEqual(radice_svg.tag, f"{SPAZIO_NOMI_SVG}svg")
                            # Il ciclo dei nastri riusava larghezza, producendo width="16".
                            self.assertEqual(radice_svg.get("width"), larghezza_file)
                            self.assertEqual(radice_svg.get("height"), altezza_file)
                            self.assertNotIn("preserveAspectRatio", radice_svg.attrib)
                        with self.subTest(gruppo="viewBox"):
                            # Le coordinate usano dieci cifre significative.
                            self.controlla_viewbox(radice_svg.attrib["viewBox"], riquadro,
                                                   tolleranza_relativa=1e-9)
                        with self.subTest(gruppo="transform"):
                            self.controlla_assenza_transform(radice_svg)
                        with self.subTest(gruppo="rettangoli"):
                            rettangoli = radice_svg.findall(f".//{SPAZIO_NOMI_SVG}rect")
                            self.assertTrue(rettangoli)
                            self.assertEqual(rettangoli[0].get("fill"), colori["sfondo"])
                            for rettangolo in rettangoli:
                                self.assertEqual(rettangolo.get("x", "0"), "0")
                                self.assertEqual(rettangolo.get("y", "0"), "0")
                                self.assertEqual(rettangolo.get("width"), "3840")
                                self.assertEqual(rettangolo.get("height"), "2160")
                        with self.subTest(gruppo="logo"):
                            self.controlla_logo(radice_svg, nome_logo, riquadro)

    def controlla_logo(self, radice_svg, nome_logo, riquadro):
        immagini = radice_svg.findall(f".//{SPAZIO_NOMI_SVG}image")
        if nome_logo is None:
            self.assertEqual(immagini, [])
            return
        logo = self.controlla_href_logo(radice_svg, immagini, nome_logo)
        x, y = (float(logo.get(chiave, "0")) for chiave in ("x", "y"))
        larghezza_logo, altezza_logo = (float(logo.attrib[k]) for k in ("width", "height"))
        x_riquadro, y_riquadro, larghezza_riquadro, altezza_riquadro = riquadro
        self.assertGreater(larghezza_logo, 0)
        self.assertEqual(larghezza_logo, altezza_logo)
        self.assertAlmostEqual(x + larghezza_logo / 2, 1920, delta=1e-9)
        self.assertGreaterEqual(x, x_riquadro)
        self.assertGreaterEqual(y, y_riquadro)
        self.assertLessEqual(x + larghezza_logo, x_riquadro + larghezza_riquadro)
        self.assertLessEqual(y + altezza_logo, y_riquadro + altezza_riquadro)

    def test_logo_di_lato_dispari_centrato(self):
        palette, variante = CASI_PALETTE[0]
        with mock.patch.object(genera, "LATO_LOGO", 761):
            radice_svg = ET.fromstring(
                genera.sfondo_svg(palette, variante, palette[variante], "logo-sintetico.svg")
            )
        immagini = radice_svg.findall(f".//{SPAZIO_NOMI_SVG}image")
        logo = self.controlla_href_logo(radice_svg, immagini, "logo-sintetico.svg")
        x, y, larghezza, altezza = (float(logo.attrib[k]) for k in ("x", "y", "width", "height"))
        self.assertEqual((larghezza, altezza), (761, 761))
        self.assertEqual((x + larghezza / 2, y + altezza / 2), (1920, 1080 - 60))

    def test_svg_con_dimensioni_e_riquadro_predefiniti(self):
        for palette, variante in CASI_PALETTE:
            with self.subTest(palette=palette["id"], variante=variante):
                radice_svg = ET.fromstring(
                    genera.sfondo_svg(palette, variante, palette[variante], None)
                )
                self.assertEqual(radice_svg.get("width"), "3840")
                self.assertEqual(radice_svg.get("height"), "2160")
                self.controlla_viewbox(radice_svg.attrib["viewBox"], (0, 0, 3840, 2160))
                self.controlla_assenza_transform(radice_svg)


class TestGenerazione(VerificheSVG, unittest.TestCase):
    def leggi_testo_generato(self, percorso):
        dati = percorso.read_bytes()
        self.assertNotIn(b"\r", dati, msg=str(percorso))
        return dati.decode("utf-8")

    def esegui_genera(self, radice, cartella_temporanea):
        uscita = Path(cartella_temporanea) / "uscita"
        try:
            risultato = subprocess.run(
                [sys.executable, "-I", "-B", str(PERCORSO_GENERA), str(radice), str(uscita)],
                cwd=cartella_temporanea,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
        except subprocess.TimeoutExpired as errore:
            stderr, stdout = (
                flusso.decode("utf-8", errors="replace") if isinstance(flusso, bytes)
                else flusso or ""
                for flusso in (errore.stderr, errore.stdout)
            )
            self.fail(f"{errore}\nstderr:\n{stderr}\nstdout:\n{stdout}")
        self.assertEqual(risultato.returncode, 0,
                         msg=f"stderr:\n{risultato.stderr}\nstdout:\n{risultato.stdout}")
        return uscita

    def test_main_genera_schemi_sfondi_e_riepilogo(self):
        with tempfile.TemporaryDirectory() as cartella_temporanea:
            uscita = self.esegui_genera(RADICE, cartella_temporanea)
            riepilogo_atteso = []

            for palette in PALETTE:
                compatto = nome_senza_spazi(palette)
                schemi = {
                    variante: compatto + NOMI_VARIANTE[variante]
                    for variante in varianti_presenti(palette)
                }
                riepilogo_atteso.append({
                    "id": palette["id"],
                    "nome": palette["nome"],
                    "sito": palette["sito"],
                    "predefinita": palette.get("predefinita", False),
                    "variante_predefinita": palette["variante_predefinita"],
                    "sfondo": compatto,
                    "schemi": schemi,
                })
                cartella_sfondo = uscita / "wallpapers" / compatto
                logo = RADICE / palette["logo"]
                nome_logo = "logo" + logo.suffix
                with self.subTest(palette=palette["id"], file="metadata.json"):
                    metadati = json.loads(
                        self.leggi_testo_generato(cartella_sfondo / "metadata.json")
                    )
                    self.assertEqual(metadati["KPlugin"]["Id"], compatto)
                    self.assertEqual(metadati["KPlugin"]["Name"], palette["nome"])

                for variante, cartella in CARTELLE_IMMAGINI.items():
                    with self.subTest(palette=palette["id"], variante=variante):
                        immagini = cartella_sfondo / "contents" / cartella
                        if variante not in schemi:
                            self.assertFalse(immagini.exists())
                            continue

                        colori = palette[variante]
                        nome_schema = schemi[variante]
                        descrizione = f"{palette['nome']} {NOMI_VARIANTE[variante]}"
                        with self.subTest(gruppo="Konsole"):
                            percorso_konsole = uscita / "konsole" / f"{nome_schema}.colorscheme"
                            testo_konsole = self.leggi_testo_generato(percorso_konsole)
                            konsole = leggi_schema(testo_konsole)
                            self.assertEqual(konsole["General"]["Description"], descrizione)
                            esadecimale = colori["sfondo"].lstrip("#")
                            sfondo_rgb = ",".join(
                                str(int(esadecimale[i:i + 2], 16)) for i in (0, 2, 4)
                            )
                            self.assertEqual(konsole["Background"]["Color"], sfondo_rgb)
                            self.assertEqual(
                                testo_konsole, genera.schema_konsole(palette, variante, colori)
                            )

                        with self.subTest(gruppo="KDE"):
                            percorso_kde = uscita / "color-schemes" / f"{nome_schema}.colors"
                            testo_kde = self.leggi_testo_generato(percorso_kde)
                            kde = leggi_schema(testo_kde)
                            self.assertEqual(kde["General"]["ColorScheme"], nome_schema)
                            self.assertEqual(kde["General"]["Name"], descrizione)
                            self.assertEqual(
                                testo_kde, genera.schema_kde(palette, variante, colori, nome_schema)
                            )

                        with self.subTest(gruppo="cartella e logo"):
                            self.assertEqual({file.name for file in immagini.iterdir()},
                                             set(NOMI_SFONDI) | {nome_logo})
                            self.assertEqual((immagini / nome_logo).read_bytes(), logo.read_bytes())
                        for nome, larghezza, altezza, riquadro in genera.FORMATI_SFONDO:
                            with self.subTest(gruppo="SVG", formato=nome):
                                testo_svg = self.leggi_testo_generato(immagini / nome)
                                radice_svg = ET.fromstring(testo_svg)
                                rettangolo = radice_svg.find(f".//{SPAZIO_NOMI_SVG}rect")
                                self.assertIsNotNone(rettangolo)
                                self.assertEqual(rettangolo.get("fill"), colori["sfondo"])
                                loghi = radice_svg.findall(f".//{SPAZIO_NOMI_SVG}image")
                                self.controlla_href_logo(radice_svg, loghi, nome_logo)
                                self.controlla_assenza_transform(radice_svg)
                                self.assertEqual(testo_svg, genera.sfondo_svg(
                                    palette, variante, colori, nome_logo,
                                    larghezza, altezza, riquadro,
                                ))

            for cartella, estensione in (("color-schemes", ".colors"), ("konsole", ".colorscheme")):
                with self.subTest(cartella=cartella):
                    nomi_file = {file.name for file in (uscita / cartella).iterdir()}
                    self.assertEqual(len(nomi_file), len(CASI_PALETTE))
                    self.assertEqual(nomi_file, {
                        nome + estensione
                        for voce in riepilogo_atteso
                        for nome in voce["schemi"].values()
                    })

            riepilogo = json.loads(self.leggi_testo_generato(uscita / "palettes.json"))
            self.assertEqual(riepilogo, riepilogo_atteso)

    def test_main_genera_la_palette_alto_contrasto(self):
        with tempfile.TemporaryDirectory() as cartella_temporanea:
            uscita = self.esegui_genera(RADICE, cartella_temporanea)
            schemi = {"chiaro": "TumasAltoContrastoChiaro", "scuro": "TumasAltoContrastoScuro"}
            for nome in schemi.values():
                for cartella, estensione in (("color-schemes", ".colors"),
                                             ("konsole", ".colorscheme")):
                    percorso = uscita / cartella / (nome + estensione)
                    with self.subTest(file=percorso):
                        self.leggi_testo_generato(percorso)

            riepilogo = json.loads(self.leggi_testo_generato(uscita / "palettes.json"))
            self.assertEqual(
                [voce["schemi"] for voce in riepilogo if voce["id"] == "tumas-contrasto"],
                [schemi],
            )

    def test_main_sistema_scrive_testo_in_lf(self):
        def controlla_svg(comando, **_):
            self.leggi_testo_generato(Path(comando[-1]))

        script = RADICE / "scripts" / "genera-sistema.py"
        with tempfile.TemporaryDirectory() as cartella_temporanea:
            uscita = Path(cartella_temporanea)
            with (
                mock.patch.object(sys, "argv", [str(script), str(RADICE), str(uscita)]),
                mock.patch("shutil.which", return_value="rsvg-convert"),
                mock.patch("subprocess.run", side_effect=controlla_svg) as converti,
                redirect_stdout(io.StringIO()),
                self.assertRaises(SystemExit) as esito,
            ):
                runpy.run_path(str(script), run_name="__main__")
            self.assertEqual(esito.exception.code, 0)
            converti.assert_called()
            for nome in (
                "temi.json",
                "tumas-it/anaconda/fedora.css",
                "tumas-it/plymouth/tumas-it.plymouth",
                "tumas-it/plymouth/tumas-it.script",
                "tumas-it/splash/Splash.qml",
                "tumas-it/splash/images/anello.svg",
            ):
                with self.subTest(file=nome):
                    self.leggi_testo_generato(uscita / "sistema" / nome)

            self.assertFalse((uscita / "sistema" / "tumas-contrasto").exists())
            temi = json.loads(self.leggi_testo_generato(uscita / "sistema" / "temi.json"))
            self.assertNotIn("tumas-contrasto", [tema["id"] for tema in temi])

    def test_main_con_sola_variante_scura_e_logo_mancante(self):
        percorso_tumas_it = RADICE / "palettes" / "tumas-it.toml"
        colori = tomllib.loads(percorso_tumas_it.read_text(encoding="utf-8"))["scuro"]
        righe = [
            'id = "prova"',
            'nome = "Prova Sola Scura"',
            'sito = "https://example.invalid"',
            'variante_predefinita = "scuro"',
            'logo = "logos/manca.png"',
            "",
            "[scuro]",
        ]
        for chiave, valore in colori.items():
            self.assertIsInstance(valore, str, msg=chiave)
            righe.append(f"{chiave} = {json.dumps(valore, ensure_ascii=False)}")

        with tempfile.TemporaryDirectory() as cartella_temporanea:
            radice = Path(cartella_temporanea) / "radice"
            cartella_palette = radice / "palettes"
            cartella_palette.mkdir(parents=True)
            (cartella_palette / "prova.toml").write_text("\n".join(righe) + "\n", encoding="utf-8")
            uscita = self.esegui_genera(radice, cartella_temporanea)

            for cartella, nome in (("konsole", "ProvaSolaScuraScuro.colorscheme"),
                                   ("color-schemes", "ProvaSolaScuraScuro.colors")):
                with self.subTest(cartella=cartella):
                    percorso = uscita / cartella / nome
                    self.assertEqual(set(percorso.parent.iterdir()), {percorso})
                    self.assertTrue(percorso.is_file())
            contenuti = uscita / "wallpapers" / "ProvaSolaScura" / "contents"
            immagini = contenuti / CARTELLE_IMMAGINI["scuro"]
            self.assertEqual({file.name for file in immagini.iterdir()}, set(NOMI_SFONDI))
            self.assertFalse((contenuti / CARTELLE_IMMAGINI["chiaro"]).exists())
            self.assertEqual(list(uscita.rglob("logo.*")), [])
            for nome in NOMI_SFONDI:
                with self.subTest(formato=nome):
                    radice_svg = ET.parse(immagini / nome).getroot()
                    self.controlla_assenza_transform(radice_svg)
                    self.assertEqual(radice_svg.findall(f".//{SPAZIO_NOMI_SVG}image"), [])

            riepilogo = json.loads((uscita / "palettes.json").read_text(encoding="utf-8"))
            self.assertEqual(len(riepilogo), 1)
            self.assertIs(riepilogo[0]["predefinita"], False)
            self.assertEqual(riepilogo[0]["schemi"], {"scuro": "ProvaSolaScuraScuro"})


if __name__ == "__main__":
    unittest.main()
