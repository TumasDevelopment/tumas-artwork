"""Prova a mutazioni dei test di genera.py.

Copia test, script, palette e loghi in una cartella temporanea, introduce un errore alla volta
in scripts/genera.py e lancia i test: ogni errore deve far fallire almeno un
test. La copia di lavoro non viene toccata.

Uso, dalla radice del repository: python3 -I -B tests/mutazioni/mutazioni.py .
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ORIGINE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]

MUTAZIONI = [
    ("larghezza sovrascritta dal ciclo dei nastri (width=16)", [
        ("for spessore, opacita in", "for larghezza, opacita in"),
        ('stroke-width="{spessore - i * 4}"', 'stroke-width="{larghezza - i * 4}"'),
    ]),
    ("Color0 scuro dal testo invece che da superficie_alta", [
        ('v["superficie_alta"] if scuro else v["testo"],', 'v["testo"] if scuro else v["testo"],'),
    ]),
    ("ColorNFaint con quota 0.30", [
        ('deboli = [mescola(c, v["sfondo"], 0.35) for c in ansi]',
         'deboli = [mescola(c, v["sfondo"], 0.30) for c in ansi]'),
    ]),
    ("intensi delle chiare verso il nero", [
        ('verso = BIANCO if scuro else v["testo"]', 'verso = BIANCO if scuro else NERO'),
    ]),
    ("Color7Intense scuro con quota 0.6", [
        ('intensi[7] = mescola(v["testo"], BIANCO, 0.5) if scuro else v["superficie"]',
         'intensi[7] = mescola(v["testo"], BIANCO, 0.6) if scuro else v["superficie"]'),
    ]),
    ("BackgroundFaint dalla superficie", [
        ('"BackgroundFaint": v["sfondo"],', '"BackgroundFaint": v["superficie"],'),
    ]),
    ("ForegroundFaint con quota 0.30", [
        ('"ForegroundFaint": mescola(v["testo"], v["sfondo"], 0.35),',
         '"ForegroundFaint": mescola(v["testo"], v["sfondo"], 0.30),'),
    ]),
    ("ForegroundIntense con quota 0.4", [
        ('"ForegroundIntense": mescola(v["testo"], BIANCO if scuro else NERO, 0.5),',
         '"ForegroundIntense": mescola(v["testo"], BIANCO if scuro else NERO, 0.4),'),
    ]),
    ("Wallpaper non vuoto", [
        ('"Wallpaper=",', '"Wallpaper=x",'),
    ]),
    ("Description senza variante", [
        ('''f"Description={palette['nome']} {NOMI_VARIANTE[variante]}",''',
         '''f"Description={palette['nome']}",'''),
    ]),
    ("preserveAspectRatio sulla radice", [
        ('<svg xmlns="http://www.w3.org/2000/svg" width=',
         '<svg xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none" width='),
    ]),
    ("ritaglio verticale non centrato", [
        ("((LARGHEZZA - TAGLIO_VERTICALE) / 2, 0,", "((LARGHEZZA - TAGLIO_VERTICALE) / 3, 0,"),
    ]),
    ("TAGLIO_VERTICALE sbagliato", [
        ("TAGLIO_VERTICALE = ALTEZZA * 1440 / 2960", "TAGLIO_VERTICALE = ALTEZZA * 1440 / 2950"),
    ]),
    ("viewBox con 4 cifre", [
        ('f"{n:.10g}"', 'f"{n:.4g}"'),
    ]),
    ("primo rect con la superficie", [
        ('fill="{v["sfondo"]}"/>', 'fill="{v["superficie"]}"/>'),
    ]),
    ("logo mai inserito", [
        ("    if nome_logo:", "    if False:"),
    ]),
    ("arrotondamento di mescola per troncamento", [
        ("m = [round(x + (y - x) * quota_b)", "m = [int(x + (y - x) * quota_b)"),
    ]),
    ("kde con lo spazio dopo la virgola", [
        ('return ",".join(str(c) for c in rgb(esadecimale))',
         'return ", ".join(str(c) for c in rgb(esadecimale))'),
    ]),
    ("main: scuro scritto in images", [
        ('"images_dark" if variante == "scuro" else "images")',
         '"images" if variante == "scuro" else "images")'),
    ]),
    ("main: nomi degli schemi in palettes.json", [
        ('voce["schemi"][variante] = nome_schema',
         'voce["schemi"][variante] = nome_schema.lower()'),
    ]),
    ("main: estensione degli schemi di Konsole", [
        ('(uscita / "konsole" / f"{nome_schema}.colorscheme")',
         '(uscita / "konsole" / f"{nome_schema}.colors")'),
    ]),
    # Secondo giro: le regressioni elencate nel compito test-genera-2.md.
    ("primo rect con le dimensioni del file", [
        ('<rect width="{LARGHEZZA}" height="{ALTEZZA}" fill="{v["sfondo"]}"/>',
         '<rect width="{larghezza}" height="{altezza}" fill="{v["sfondo"]}"/>'),
    ]),
    ("x del logo dalla larghezza del file", [
        ('x="{(LARGHEZZA - lato) // 2}"', 'x="{(larghezza - lato) // 2}"'),
    ]),
    ("main: images e images_dark scambiati", [
        ('"images_dark" if variante == "scuro" else "images")',
         '"images" if variante == "scuro" else "images_dark")'),
    ]),
    ("main: Konsole sempre con i colori scuri", [
        ('schema_konsole(palette, variante, v), encoding="utf-8")',
         'schema_konsole(palette, variante, palette["scuro"]), encoding="utf-8")'),
    ]),
    ("main: logo mai copiato", [
        ("            if logo.is_file():", "            if False:"),
    ]),
    ("ColorScheme in minuscolo", [
        ('f"ColorScheme={nome_schema}",', 'f"ColorScheme={nome_schema.lower()}",'),
    ]),
    ("main: KPlugin.Id in minuscolo", [
        ('"Id": compatto,', '"Id": compatto.lower(),'),
    ]),
    ("main: sito vuoto in palettes.json", [
        ('"sito": palette["sito"],', '"sito": "",'),
    ]),
    ("formato 5K con larghezza float", [
        ('("5120x2880.jxl.svg", 5120, 2880,', '("5120x2880.jxl.svg", 5120.0, 2880,'),
    ]),
    ("main: varianti mancanti non saltate", [
        ("if variante not in palette:", "if False:"),
    ]),
    ("transform sul logo", [
        ('<image href="{nome_logo}"', '<image transform="translate(10 0)" href="{nome_logo}"'),
    ]),
    ("logo di lato dispari arrotondato per difetto", [
        ('x="{(LARGHEZZA - lato) / 2:.10g}"', 'x="{(LARGHEZZA - lato) // 2:.10g}"'),
        ('y="{(ALTEZZA - lato) / 2 - 60:.10g}"', 'y="{(ALTEZZA - lato) // 2 - 60:.10g}"'),
    ]),
    ("href del logo sbagliato", [
        ('<image href="{nome_logo}"', '<image href="x{nome_logo}"'),
    ]),
    ("href doppio sul logo", [
        ('<svg xmlns="http://www.w3.org/2000/svg"',
         '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'),
        ('<image href="{nome_logo}"', '<image href="{nome_logo}" xlink:href="{nome_logo}"'),
    ]),
]

# Riscritture equivalenti: i test devono continuare a passare.
EQUIVALENTI = [
    ("viewBox con 12 cifre", [
        ('f"{n:.10g}"', 'f"{n:.12g}"'),
    ]),
    ("TAGLIO_VERTICALE con le operazioni in altro ordine", [
        ("TAGLIO_VERTICALE = ALTEZZA * 1440 / 2960", "TAGLIO_VERTICALE = ALTEZZA / 2960 * 1440"),
    ]),
    ("viewBox con le virgole", [
        ('" ".join(f"{n:.10g}" for n in riquadro)', '",".join(f"{n:.10g}" for n in riquadro)'),
    ]),
    ("xlink:href sul logo", [
        ('<svg xmlns="http://www.w3.org/2000/svg"',
         '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'),
        ('<image href="{nome_logo}"', '<image xlink:href="{nome_logo}"'),
    ]),
]

# Adatta i riferimenti al sorgente corrente mantenendo le tuple storiche:
# la prima voce viene da N8 (logo centrato con /), la seconda da newline="\n" (LF).
AGGIORNAMENTI_RIFERIMENTI = {
    'x="{(LARGHEZZA - lato) // 2}"': ('// 2}', '/ 2:.10g}'),
    'schema_konsole(palette, variante, v), encoding="utf-8")': (
        'encoding="utf-8")', 'encoding="utf-8", newline="\\n")',
    ),
}


def esegui_test(cartella, tmpdir, numero_atteso):
    ambiente = {
        "PATH": os.defpath,
        "TMPDIR": str(tmpdir),
        "PYTHONDONTWRITEBYTECODE": "1",
        "LC_ALL": "C.UTF-8",
    }
    if os.name == "nt":
        ambiente["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", r"C:\Windows")
    esito = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", "tests"],
        cwd=cartella, env=ambiente, stdin=subprocess.DEVNULL, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=600,
    )
    righe = [r for r in esito.stderr.splitlines() if r.strip()]
    riepilogo = righe[-1] if righe else "nessuna uscita da unittest"
    conteggi = re.findall(r"^Ran (\d+) tests? in [\d.]+s$", esito.stderr, re.MULTILINE)
    numero = int(conteggi[-1]) if conteggi else 0
    if numero == 0:
        raise ValueError(f"unittest non ha completato alcun test: {riepilogo}")
    saltati = re.search(r"\bskipped=(\d+)\b", riepilogo)
    if saltati and int(saltati[1]) == numero:
        raise ValueError(f"unittest ha saltato tutti i {numero} test: {riepilogo}")
    if numero_atteso is not None and numero != numero_atteso:
        raise ValueError(f"unittest ha eseguito {numero} test, attesi {numero_atteso}: {riepilogo}")
    problemi = [r for r in righe if r.startswith(("FAIL: ", "ERROR: "))]
    if any("unittest.loader._FailedTest" in r for r in problemi):
        raise ValueError("unittest non ha potuto caricare i test")
    falliti = sorted({r.split()[1] for r in problemi})
    if esito.returncode != 0 and not (falliti and riepilogo.startswith("FAILED (")):
        raise ValueError(f"uscita {esito.returncode} senza test falliti: {riepilogo}")
    return esito.returncode, riepilogo, falliti, numero


def prepara_copia(cartella_temporanea):
    copia = cartella_temporanea / "repo"
    copia.mkdir()
    for nome in ("tests", "scripts", "palettes", "logos"):
        origine = ORIGINE / nome
        destinazione = copia / nome
        if origine.is_symlink():
            destinazione.symlink_to(origine.readlink())
        else:
            shutil.copytree(origine, destinazione, symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
    base = copia.resolve()
    for percorso in copia.rglob("*"):
        if percorso.is_symlink() and not percorso.resolve().is_relative_to(base):
            raise ValueError(f"link fuori dalla copia: {percorso.relative_to(copia)}")
    return copia


def prova(sostituzioni=(), numero_atteso=None):
    with tempfile.TemporaryDirectory() as cartella_temporanea:
        radice = Path(cartella_temporanea)
        copia = prepara_copia(radice)
        if sostituzioni:
            percorso = copia / "scripts" / "genera.py"
            testo = percorso.read_text(encoding="utf-8")
            for vecchio, nuovo in sostituzioni:
                aggiornamento = AGGIORNAMENTI_RIFERIMENTI.get(vecchio)
                if aggiornamento:
                    vecchio = vecchio.replace(*aggiornamento)
                    nuovo = nuovo.replace(*aggiornamento)
                conta = testo.count(vecchio)
                if conta != 1:
                    raise ValueError(f"il testo da sostituire compare {conta} volte: {vecchio}")
                testo = testo.replace(vecchio, nuovo)
            percorso.write_text(testo, encoding="utf-8", newline="\n")
        tmpdir = radice / "tmp"
        tmpdir.mkdir()
        return esegui_test(copia, tmpdir, numero_atteso)


def verifica_casi(casi, numero_atteso, *, equivalenti):
    riusciti = 0
    for nome, sostituzioni in casi:
        try:
            codice, riepilogo, falliti, _ = prova(sostituzioni, numero_atteso)
        except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as errore:
            print(f"[ERRORE] {nome}: {errore}")
            continue
        if equivalenti:
            if codice == 0:
                riusciti += 1
                print(f"[passa] {nome}")
            else:
                print(f"[falso allarme] {nome} - {riepilogo} - {', '.join(falliti)}")
        elif codice != 0:
            riusciti += 1
            print(f"[rilevata] {nome} - {riepilogo} - {', '.join(falliti)}")
        else:
            print(f"[NON rilevata] {nome}")
    return riusciti


def main():
    print("Python", sys.version.split()[0])
    try:
        codice, riepilogo, _, numero = prova()
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as errore:
        print(f"[ERRORE] Controllo senza mutazioni: {errore}")
        return 1
    controllo_ok = codice == 0 and riepilogo == "OK"
    print("Controllo senza mutazioni:", "passa" if controllo_ok else "FALLISCE",
          "-", numero, "test -", riepilogo)
    if not controllo_ok:
        return 1

    rilevate = verifica_casi(MUTAZIONI, numero, equivalenti=False)
    print(f"Mutazioni rilevate: {rilevate} su {len(MUTAZIONI)}")
    passate = verifica_casi(EQUIVALENTI, numero, equivalenti=True)
    print(f"Equivalenti passate: {passate} su {len(EQUIVALENTI)}")
    tutto_bene = rilevate == len(MUTAZIONI) and passate == len(EQUIVALENTI)
    print("Esito complessivo:", "tutto in ordine" if tutto_bene else "DA CONTROLLARE")
    return 0 if tutto_bene else 1


if __name__ == "__main__":
    sys.exit(main())
