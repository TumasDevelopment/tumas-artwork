# tumas-artwork

La grafica di **Tumas OS**: palette, loghi, font, icone e sfondi.

Le palette sono la fonte di verità. Schemi colore di KDE Plasma e sfondi si
**generano** da lì, così un colore si cambia in un posto solo.

## Struttura

| Cartella | Contenuto |
|---|---|
| `palettes/` | Una palette per file TOML: `tumas-it` (predefinita), `tumas-org`, `tumas-net` |
| `logos/` | Loghi dei tre marchi, presi dai siti tumas.it, tumas.org e tumas.net |
| `icons/` | Icona `tumas-os` (logo Tumas IT) nelle misure standard di hicolor |
| `fonts/` | Public Sans, font dell'interfaccia (JetBrains Mono arriva dai pacchetti Fedora) |
| `scripts/` | `contrasto.py`, `genera.py`, `genera-png.sh`, `anteprima.sh` |
| `Containerfile` | Ambiente Fedora 45 che esegue gli script |

## Le palette

Ogni palette ha una variante `scuro` e una `chiaro`, con gli stessi ruoli:

- `sfondo`, `superficie`, `superficie_alta`: fondi, dal più profondo al più alto;
- `testo`, `testo_secondario`, `testo_debole`: tre livelli di testo;
- `accento`, `accento_hover`, `testo_su_accento`: colore principale e testo sopra di esso;
- `secondario`, `terziario`: accenti aggiuntivi;
- `errore`, `avviso`, `successo`: colori di stato.

`origine = "sito"` indica colori presi dal sito del marchio. `origine = "ricavata"`
indica varianti create per Tumas OS, perché il sito non le ha: le versioni chiare
di Tumas IT e Tumas Development.

## Contrasto

`scripts/contrasto.py` verifica le WCAG 2.2, livello AA:

- tutti i testi hanno contrasto di almeno 4,5:1 su tutti i fondi;
- anche accenti e colori di stato, usati come testo, hanno almeno 4,5:1;
- l'accento al passaggio del mouse ha almeno 3:1 sullo sfondo.

Se una regola non è rispettata, la generazione si ferma, sia qui sia nella
costruzione di Tumas OS.

## Generare e vedere la grafica

Serve Podman (sul Mac, con la macchina avviata):

```bash
scripts/anteprima.sh
```

Il risultato finisce in `build/`, che non va nel repository:

- `color-schemes/*.colors`: 6 schemi colore di Plasma (3 palette, chiari e scuri);
- `wallpapers/<Nome>/`: pacchetti sfondo di Plasma con l'immagine 4K chiara
  (`images/`) e scura (`images_dark/`). Plasma sceglie quella giusta in base
  allo schema colori;
- `palettes.json`: riepilogo per gli strumenti Tumas.

`tumas-image` esegue gli stessi script durante la costruzione del sistema.

## Fonti e licenze

- **Loghi** (`logos/`, `icons/`): marchi di Tumas, tutti i diritti riservati.
  Provengono da:
  - tumas.it: `/assets/loghi/concept-logot.it-rosa.png` e `/assets/loghi/t.it-anim.webp`;
  - tumas.org: `/assets/tumas-foundation.png` e `/icon.png`;
  - tumas.net: `/icon.svg`.
- **Public Sans** v2.001: [uswds/public-sans](https://github.com/uswds/public-sans),
  licenza SIL Open Font License 1.1 (`fonts/public-sans/OFL.txt`).
- **Palette, sfondi e script**: repository privato fino a Tumas OS 1.0. Alla 1.0
  è prevista la licenza CC BY-SA 4.0 per la grafica e GPL-3.0 per gli script.
  I loghi restano esclusi, perché sono marchi.
