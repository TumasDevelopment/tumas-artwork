"""Test dei temi e dei nomi degli avatar generati da genera-sistema.py."""

import io
import json
import runpy
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

RADICE = Path(__file__).resolve().parent.parent
SCRIPT = RADICE / "scripts" / "genera-sistema.py"
DISEGNI = ("Logo", "Anello", "Orbite", "Nastri", "Bagliore", "Sfumatura")
PREFISSI_ATTESI = {
    "solarized": "Solarized",
    "solarized-chiaro": "Solarized Chiaro",
    "tumas-it": "Tumas",
    "tumas-net": "Tumas Development",
    "tumas-org": "Tumas Foundation",
}


class TestAvatar(unittest.TestCase):
    def esegui_generatore(self, radice, uscita, converti):
        with (
            mock.patch.object(sys, "argv", [str(SCRIPT), str(radice), str(uscita)]),
            mock.patch("shutil.which", return_value="rsvg-convert"),
            mock.patch("subprocess.run", new=converti),
            redirect_stdout(io.StringIO()),
            self.assertRaises(SystemExit) as esito,
        ):
            runpy.run_path(str(SCRIPT), run_name="__main__")
        return esito.exception.code

    def errore_per_palette(self, contenuti):
        with tempfile.TemporaryDirectory() as cartella:
            radice = Path(cartella)
            palette = radice / "palettes"
            palette.mkdir()
            for nome, contenuto in contenuti.items():
                (palette / nome).write_text(contenuto, encoding="utf-8")
                logo = radice / tomllib.loads(contenuto)["logo"]
                logo.parent.mkdir(parents=True, exist_ok=True)
                logo.touch()
            uscita = radice / "out"
            converti = mock.Mock()
            with redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(self.esegui_generatore(radice, uscita, converti), 1)
            converti.assert_not_called()
            self.assertFalse(uscita.exists())
            return stderr.getvalue()

    def test_nomi_dei_file_e_del_manifesto_unici_per_tema(self):
        destinazioni = {}

        def raccogli_nomi(comando, **_):
            file = Path(comando[comando.index("--output") + 1])
            if file.parent.name == "avatar":
                destinazioni.setdefault(file.parent.parent.name, []).append(file.name)

        with tempfile.TemporaryDirectory() as cartella:
            uscita = Path(cartella)
            self.assertEqual(self.esegui_generatore(RADICE, uscita, raccogli_nomi), 0)
            temi = json.loads((uscita / "sistema" / "temi.json").read_text(encoding="utf-8"))

        attesi = {id_tema: [f"{prefisso} {disegno}" for disegno in DISEGNI]
                  for id_tema, prefisso in PREFISSI_ATTESI.items()}
        self.assertEqual({tema["id"]: tema["avatar"] for tema in temi}, attesi)
        self.assertEqual(destinazioni, {id_tema: [f"{nome}.png" for nome in nomi]
                                       for id_tema, nomi in attesi.items()})
        nomi = [nome for tema in temi for nome in tema["avatar"]]
        self.assertEqual(len(nomi), len(set(nomi)))

    def test_manifesto_completo(self):
        with tempfile.TemporaryDirectory() as cartella:
            uscita = Path(cartella)
            self.assertEqual(self.esegui_generatore(RADICE, uscita, mock.Mock()), 0)
            temi = json.loads((uscita / "sistema" / "temi.json").read_text(encoding="utf-8"))

        attesi = (
            ("solarized", "Solarized", "scuro"),
            ("solarized-chiaro", "Solarized Chiaro", "chiaro"),
            ("tumas-it", "Tumas IT", "scuro"),
            ("tumas-net", "Tumas Development", "scuro"),
            ("tumas-org", "Tumas Foundation", "chiaro"),
        )
        self.assertEqual(temi, [
            {"id": id_tema, "nome": nome, "variante": variante, "plymouth": id_tema,
             "avatar": [f"{PREFISSI_ATTESI[id_tema]} {disegno}" for disegno in DISEGNI]}
            for id_tema, nome, variante in attesi
        ])

    def test_nomi_duplicati_fermano_il_generatore_prima_di_disegnare(self):
        originale = (RADICE / "palettes" / "tumas-it.toml").read_text(encoding="utf-8")
        omonima = (originale.replace('id = "tumas-it"', 'id = "prova"')
                   .replace('nome = "Tumas IT"', 'nome = "Tumas"')
                   .replace("predefinita = true", "predefinita = false"))
        errore = self.errore_per_palette({"tumas-it.toml": originale, "prova.toml": omonima})
        self.assertIn("Nomi di avatar duplicati (prefisso 'Tumas')", errore)
        self.assertIn("(tumas-it)", errore)
        self.assertIn("(prova)", errore)

    def test_id_duplicati_fermano_il_generatore_prima_di_disegnare(self):
        originale = (RADICE / "palettes" / "tumas-it.toml").read_text(encoding="utf-8")
        duplicata = (originale.replace('nome = "Tumas IT"', 'nome = "Prova"')
                     .replace("predefinita = true", "predefinita = false"))
        errore = self.errore_per_palette({"tumas-it.toml": originale, "prova.toml": duplicata})
        self.assertIn("Id di tema duplicato 'tumas-it'", errore)
        self.assertIn("tumas-it.toml", errore)
        self.assertIn("prova.toml", errore)

    def test_varianti_non_valide_o_ripetute(self):
        originale = (RADICE / "palettes" / "tumas-it.toml").read_text(encoding="utf-8")
        palette, sistema = originale.split("\n[[sistema]]\n", 1)
        casi = (
            ("neutro", "non definita", palette, sistema.replace('"scuro"', '"neutro"')),
            ("chiaro", "non definita", palette.replace("\n[chiaro]\n", "\n[altro]\n"),
             sistema.replace('"scuro"', '"chiaro"')),
            ("scuro", "ripetuta", palette, f"{sistema}\n[[sistema]]\n{sistema}"),
        )
        for variante, motivo, metadati, tabelle in casi:
            with self.subTest(variante=variante, motivo=motivo):
                errore = self.errore_per_palette({"prova.toml": f"{metadati}\n[[sistema]]\n{tabelle}"})
                self.assertIn("prova.toml", errore)
                self.assertIn(f"variante {variante!r} {motivo}", errore)

    def test_sistema_richiede_una_lista_non_vuota_di_tabelle(self):
        originale = (RADICE / "palettes" / "tumas-it.toml").read_text(encoding="utf-8")
        metadati, _ = originale.split("\n[[sistema]]\n", 1)
        casi = {
            "tabella singola": originale.replace("[[sistema]]", "[sistema]"),
            "lista vuota": metadati.replace("\n[marchio]\n", "\nsistema = []\n\n[marchio]\n"),
        }
        for caso, contenuto in casi.items():
            with self.subTest(caso=caso):
                errore = self.errore_per_palette({"prova.toml": contenuto})
                self.assertIn("prova.toml", errore)
                self.assertIn("[[sistema]]", errore)


if __name__ == "__main__":
    unittest.main()
