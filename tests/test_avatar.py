"""Test dei nomi degli avatar scritti da genera-sistema.py e registrati in temi.json."""

import io
import json
import runpy
import sys
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RADICE = Path(__file__).resolve().parent.parent
SCRIPT = RADICE / "scripts" / "genera-sistema.py"
DISEGNI = ("Logo", "Anello", "Orbite", "Nastri", "Bagliore", "Sfumatura")
PREFISSI_ATTESI = {
    "solarized": "Solarized",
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

    def test_nomi_duplicati_fermano_il_generatore_prima_di_disegnare(self):
        originale = (RADICE / "palettes" / "tumas-it.toml").read_text(encoding="utf-8")
        omonima = (originale.replace('id = "tumas-it"', 'id = "prova"')
                   .replace('nome = "Tumas IT"', 'nome = "Tumas"')
                   .replace("predefinita = true", "predefinita = false"))
        with tempfile.TemporaryDirectory() as cartella:
            radice = Path(cartella)
            palette = radice / "palettes"
            palette.mkdir()
            (palette / "tumas-it.toml").write_text(originale, encoding="utf-8")
            (palette / "prova.toml").write_text(omonima, encoding="utf-8")
            logo = radice / tomllib.loads(originale)["logo"]
            logo.parent.mkdir(parents=True)
            logo.touch()
            uscita = radice / "out"
            converti = mock.Mock()
            errore = self.esegui_generatore(radice, uscita, converti)
            converti.assert_not_called()
            self.assertFalse(uscita.exists())
        self.assertIn("Nomi di avatar duplicati (prefisso 'Tumas')", errore)
        self.assertIn("(tumas-it)", errore)
        self.assertIn("(prova)", errore)


if __name__ == "__main__":
    unittest.main()
