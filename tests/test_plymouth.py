"""Test del tema Plymouth e del dialogo della passphrase per ogni palette."""

import io
import json
import re
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

RADICE = Path(__file__).resolve().parent.parent
SCRIPT = RADICE / "scripts" / "genera-sistema.py"


class TestPlymouth(unittest.TestCase):
    def test_file_del_tema_e_del_dialogo(self):
        def simula_conversione(comando, **_):
            Path(comando[comando.index("--output") + 1]).touch()

        with tempfile.TemporaryDirectory() as cartella:
            uscita = Path(cartella)
            with (
                mock.patch.object(sys, "argv", [str(SCRIPT), str(RADICE), str(uscita)]),
                mock.patch("shutil.which", return_value="rsvg-convert"),
                mock.patch("subprocess.run", side_effect=simula_conversione),
                redirect_stdout(io.StringIO()),
                self.assertRaises(SystemExit) as esito,
            ):
                runpy.run_path(str(SCRIPT), run_name="__main__")
            self.assertEqual(esito.exception.code, 0)

            sistema = uscita / "sistema"
            temi = json.loads((sistema / "temi.json").read_text(encoding="utf-8"))
            self.assertTrue(temi)
            for tema in temi:
                id_tema = tema["id"]
                with self.subTest(tema=id_tema):
                    plymouth = sistema / id_tema / "plymouth"
                    configurazione = (plymouth / f"{id_tema}.plymouth").read_text(encoding="utf-8")
                    righe = configurazione.splitlines()
                    percorso = f"/usr/share/plymouth/themes/{id_tema}"
                    self.assertEqual(righe[:2], ["[Plymouth Theme]", f"Name={tema['nome']}"])
                    self.assertRegex(righe[2],
                                     r"^Description=Avvio di Tumas OS con il logo e l'anello di .+")
                    self.assertEqual(righe[3:], [
                        "ModuleName=script", "", "[script]", f"ImageDir={percorso}",
                        f"ScriptFile={percorso}/{id_tema}.script",
                    ])
                    self.assertNotIn("two-step", configurazione)

                    script = (plymouth / f"{id_tema}.script").read_text(encoding="utf-8")
                    for stringa in (
                        "Plymouth.SetDisplayPasswordFunction", "Plymouth.SetDisplayNormalFunction",
                        "Plymouth.SetRefreshFunction", "Plymouth.SetMessageFunction",
                        "Inserisci la passphrase per sbloccare il disco", "throbber-",
                        'Image("watermark.png")', 'Image("entry.png")', 'Image("bullet.png")',
                    ):
                        self.assertIn(stringa, script)
                    self.assertNotIn("Please enter", script)
                    self.assertEqual(script.count("{"), script.count("}"))
                    chiamate = re.findall(r"\bImage\.Text\s*\(([^)]*)\)", script)
                    self.assertEqual(len(chiamate), 1)
                    argomenti = [a.strip() for a in chiamate[0].split(",")]
                    self.assertEqual(len(argomenti), 6)
                    self.assertEqual(argomenti[0], "testo")
                    for componente in argomenti[1:4]:
                        self.assertGreaterEqual(float(componente), 0.0)
                        self.assertLessEqual(float(componente), 1.0)
                    self.assertEqual(argomenti[4:], ["1", '"Public Sans 12"'])
                    self.assertFalse((plymouth / "entry.png").exists())
                    self.assertFalse((plymouth / "bullet.png").exists())


if __name__ == "__main__":
    unittest.main()
