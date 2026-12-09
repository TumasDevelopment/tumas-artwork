"""Test del controllo di contrasto eseguito in modalità isolata."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
SCRIPT = RADICE / "scripts" / "contrasto.py"
PALETTE_DI_PROVA = """\
nome = "Prova"
variante_predefinita = "scuro"

[scuro]
sfondo = "#101010"
superficie = "#181818"
superficie_alta = "#303030"
testo = "#FFFFFF"
testo_secondario = "#F0F0F0"
testo_debole = "#E0E0E0"
accento = "#ADADAD"
accento_hover = "#C0C0C0"
testo_su_accento = "#101010"
secondario = "#B2B2B2"
terziario = "#BABABA"
errore = "#C2C2C2"
avviso = "#CACACA"
successo = "#D2D2D2"

[chiaro]
sfondo = "#F0F0F0"
superficie = "#FFFFFF"
superficie_alta = "#E0E0E0"
testo = "#101010"
testo_secondario = "#181818"
testo_debole = "#303030"
accento = "#444444"
accento_hover = "#383838"
testo_su_accento = "#F0F0F0"
secondario = "#4C4C4C"
terziario = "#505050"
errore = "#545454"
avviso = "#585858"
successo = "#5C5C5C"
"""


class TestContrasto(unittest.TestCase):
    def esegui_controllo(self, cartella):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), str(cartella)],
            capture_output=True, text=True, check=False,
        )

    def controlla_palette_di_prova(self, contenuto):
        with tempfile.TemporaryDirectory() as cartella:
            (Path(cartella) / "prova.toml").write_text(contenuto, encoding="utf-8", newline="\n")
            return self.esegui_controllo(cartella)

    def test_palette_del_repository(self):
        esito = self.esegui_controllo(RADICE / "palettes")
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn("EN 301 549 (WCAG 2.1 AA)", esito.stdout)

    def test_alto_contrasto_richiede_aaa(self):
        palette = PALETTE_DI_PROVA.replace('accento = "#ADADAD"', 'accento = "#A0A0A0"')
        esito = self.controlla_palette_di_prova(palette)
        self.assertEqual(esito.returncode, 0, esito.stderr)

        esito = self.controlla_palette_di_prova(palette.replace(
            'variante_predefinita = "scuro"',
            'variante_predefinita = "scuro"\nalto_contrasto = true',
        ))
        self.assertEqual(esito.returncode, 1, esito.stderr)
        self.assertIn(
            "  - Prova (scuro): accento #A0A0A0 su superficie_alta #303030 = 5.05:1 "
            "(minimo 7.0:1)",
            esito.stderr.splitlines(),
        )

    def test_palette_alto_contrasto_del_repository_passa_aaa(self):
        esito = self.esegui_controllo(RADICE / "palettes")
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn("[OK] Tumas Alto Contrasto (scuro)", esito.stdout)
        self.assertIn("[OK] Tumas Alto Contrasto (chiaro)", esito.stdout)

    def test_controlla_le_tabelle_ansi_scure(self):
        for tabella, voce in (("ansi", "Color1"), ("ansi_intensi", "Color1Intense")):
            with self.subTest(tabella=tabella):
                esito = self.controlla_palette_di_prova(
                    PALETTE_DI_PROVA + f'\n[scuro.{tabella}]\nrosso = "#202020"\n'
                )
                self.assertEqual(esito.returncode, 1, esito.stderr)
                self.assertIn(f"Prova (scuro): {voce} #202020 su Background #101010", esito.stderr)
                self.assertIn("(minimo 4.5:1)", esito.stderr)

    def test_colore_come_testo_su_superficie_alta(self):
        esito = self.controlla_palette_di_prova(
            PALETTE_DI_PROVA.replace('secondario = "#B2B2B2"', 'secondario = "#909090"')
        )
        self.assertEqual(esito.returncode, 1, esito.stderr)
        errori = [riga for riga in esito.stderr.splitlines() if riga.startswith("  - ")]
        self.assertEqual(len(errori), 1, esito.stderr)
        self.assertIn("Prova (scuro): secondario #909090 su superficie_alta #303030", errori[0])

    def test_nero_sullo_scuro_e_bianco_sul_chiaro_sono_esenti(self):
        esito = self.controlla_palette_di_prova(PALETTE_DI_PROVA + """
[scuro.ansi]
nero = "#101010"
[scuro.ansi_intensi]
nero = "#101010"
[chiaro.ansi]
bianco = "#F0F0F0"
[chiaro.ansi_intensi]
bianco = "#F0F0F0"
""")
        self.assertEqual(esito.returncode, 0, esito.stderr)
        self.assertIn("[OK] Prova (scuro)", esito.stdout)
        self.assertIn("[OK] Prova (chiaro)", esito.stdout)

    def test_bianco_sullo_scuro_e_nero_sul_chiaro_sono_controllati(self):
        esito = self.controlla_palette_di_prova(PALETTE_DI_PROVA + """
[scuro.ansi]
bianco = "#101010"
[scuro.ansi_intensi]
bianco = "#101010"
[chiaro.ansi]
nero = "#F0F0F0"
[chiaro.ansi_intensi]
nero = "#F0F0F0"
""")
        self.assertEqual(esito.returncode, 1, esito.stderr)
        for variante, indice, fondo in (("scuro", 7, "#101010"), ("chiaro", 0, "#F0F0F0")):
            for suffisso in ("", "Intense"):
                with self.subTest(variante=variante, suffisso=suffisso):
                    self.assertIn(
                        f"Prova ({variante}): Color{indice}{suffisso} {fondo} su Background {fondo}",
                        esito.stderr,
                    )

    def test_il_testo_attenuato_e_esente(self):
        # Color1 supera 4,5:1. Color1Faint scende sotto la soglia per la miscela col fondo.
        esito = self.controlla_palette_di_prova(
            PALETTE_DI_PROVA + '\n[scuro.ansi]\nrosso = "#808080"\n'
        )
        self.assertEqual(esito.returncode, 0, esito.stderr)


if __name__ == "__main__":
    unittest.main()
