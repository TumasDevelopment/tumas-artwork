# tumas-artwork

La grafica di **Tumas OS**: palette, loghi, font, icone e sfondi.

Le palette sono la fonte di verità. Schemi colore di KDE Plasma e di Konsole,
sfondi e grafica di sistema si **generano** da lì, così un colore si cambia in
un posto solo.

## Struttura

| Cartella | Contenuto |
|---|---|
| `palettes/` | Una palette per file TOML (`tumas-it` predefinita, `tumas-org`, `tumas-net`, `solarized`, `tumas-contrasto`) |
| `logos/` | Loghi dei tre marchi, presi dai siti tumas.it, tumas.org e tumas.net |
| `icons/` | Icona `tumas-os` (logo Tumas IT) nelle misure standard di hicolor |
| `fonts/` | Public Sans, font dell'interfaccia (JetBrains Mono arriva dai pacchetti Fedora) |
| `scripts/` | `contrasto.py`, `genera.py`, `genera-png.sh`, `genera-sistema.py`, `anteprima.sh` |
| `tests/` | Test dei generatori con la libreria standard: `python3 -B -m unittest discover -s tests` |
| `tests/mutazioni/` | Prova a mutazioni dalla radice del repository con `python3 -I -B tests/mutazioni/mutazioni.py .` |
| `Containerfile` | Ambiente Fedora 45 che esegue gli script (Python 3, `rsvg-convert`, `cjxl`) |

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

`tumas-contrasto` («Tumas Alto Contrasto») è la palette WCAG 2.2 AAA, con fondo
nero o bianco e pochi colori puri. Il controllo verifica i testi a 7:1 e
`accento_hover` su `sfondo` a 4,5:1. La palette è priva di grafica di sistema.

## Contrasto

Nel quadro dell'European Accessibility Act (direttiva UE 2019/882),
`scripts/contrasto.py` usa come riferimento tecnico EN 301 549 V3.2.1, versione
armonizzata ai sensi della direttiva UE 2016/2102. Per web e software, le
clausole 9.1.4.3 / 11.1.4.3 e 9.1.4.11 / 11.1.4.11 richiamano i criteri
1.4.3 e 1.4.11 delle WCAG 2.1 AA, con le stesse soglie delle WCAG 2.2 AA.
[European Accessibility Act](https://eur-lex.europa.eu/eli/dir/2019/882/oj) ·
[Decisione di esecuzione UE 2021/1339](https://eur-lex.europa.eu/eli/dec_impl/2021/1339/oj) ·
[EN 301 549 V3.2.1](https://www.etsi.org/deliver/etsi_en/301500_301599/301549/03.02.01_60/en_301549v030201p.pdf)

- Testi, accenti e colori di stato usati come testo devono raggiungere 4,5:1
  su `sfondo`, `superficie` e `superficie_alta`. `testo_su_accento` deve
  raggiungere 4,5:1 su `accento` e `accento_hover`. Il criterio 1.4.3 ammette
  3:1 per il testo grande, ma il controllo usa 4,5:1 per tutti i testi perché
  la dimensione finale non è nota.
- In Konsole, `Foreground`, `ForegroundIntense` e i colori ANSI normali e
  intensi dello schema generato devono raggiungere 4,5:1 su `Background`. Sono
  esclusi i colori usati come fondo (`Color0` e `Color0Intense` nello scuro,
  `Color7` e `Color7Intense` nel chiaro) e le voci `Faint` del testo attenuato
  (SGR 2).
- `accento_hover` deve raggiungere 3:1 su `sfondo`, la soglia del criterio
  1.4.11 per componenti dell'interfaccia e grafica.

Il controllo precede la generazione della grafica sia nell'anteprima sia nella
costruzione di Tumas OS. Una violazione interrompe la generazione.

## Grafica di sistema

Le palette con tabelle `[[sistema]]` hanno anche la grafica di sistema per
l'avvio, lo splash di Plasma, l'installatore, la pagina finale di Plasma Setup
e gli avatar. `[[sistema]]` è un elenco con una tabella per variante.
`scripts/genera-sistema.py` genera un tema per ogni tabella. La tabella di
`tumas-it` ha questi valori.

```toml
[[sistema]]
variante = "scuro"                          # fondo e testo presi da [scuro]
anello = ["#D9437E", "#9B6CF0", "#3FBFD6"]  # banda dell'anello, dalla testa alla coda
bagliore = ["#D9437E", "#3FBFD6"]           # alone del logo: interno, esterno
```

- `variante` indica la tabella `[scuro]` o `[chiaro]` da cui prendere fondo e
  testo. Se manca, vale `variante_predefinita`. La tabella indicata deve
  esistere e ogni variante può comparire una sola volta nell'elenco.
- `anello` e `bagliore` richiedono ciascuno almeno due colori `#RRGGBB`.
- Il logo è quello indicato dalla chiave `logo` della palette.

La prima tabella usa l'id e il nome della palette. Le successive aggiungono
`-<variante>` all'id e uno spazio seguito da `<Variante>` (`Scuro` o `Chiaro`)
al nome. Gli id dei temi e i nomi degli avatar devono essere unici tra tutti
i temi.

Ogni tema genera questi file in `sistema/<id>/`.

| Cartella | Contenuto | Uso in Tumas OS |
|---|---|---|
| `plymouth/` | tema `script` con `<id>.plymouth` e `<id>.script`, `watermark.png` (logo con alone), `throbber-0001…0060.png` (anello che gira, un giro ogni 2 secondi), `entry.png` (campo della passphrase 305×34) e `bullet.png` (pallino 10×10) con i colori della variante | avvio e spegnimento, con richiesta della passphrase del disco in italiano |
| `splash/` | `Splash.qml`, `images/logo.png`, `images/anello.svg` | splash di Plasma dopo l'accesso |
| `plasma-setup/` | `tumas-benvenuto.png`, trasparente, va bene su fondo chiaro e scuro | pagina finale di Plasma Setup |
| `avatar/` | 6 immagini 512×512 con il nome del tema. Il tema predefinito usa i nomi «Tumas …» | immagini dell'account nelle Impostazioni |
| `anaconda/` | `sidebar-bg.png`, `sidebar-logo.png`, `topbar-bg.png`, `anaconda_header.png`, `fedora.css` | installatore (`images/product.img` della ISO) |

Il generatore usa `superficie_alta` per il fondo del campo e `accento` per il
bordo e i pallini di ogni variante, così il campo scuro di `spinner` può essere
sostituito da quello chiaro della palette.

`sistema/temi.json` elenca i temi generati: id, nome, variante, tema Plymouth e
avatar. I PNG non contengono testo. La richiesta della passphrase in italiano
è nel file `.script` e Plymouth la mostra all'avvio con il font di sistema.

Anche `tumas-org` e `tumas-net` hanno una tabella `[[sistema]]`.
`solarized.toml` ne ha due, che generano `solarized` per la variante scura e
`solarized-chiaro` («Solarized Chiaro») per quella chiara.
Una palette nuova va in `palettes/` con le stesse chiavi delle altre e può
includere una o più tabelle `[[sistema]]` per generare la grafica di sistema.

## Generare e vedere la grafica

Serve Podman (sul Mac, con la macchina avviata):

```bash
scripts/anteprima.sh
```

Il risultato finisce in `build/`, che non va nel repository:

- In `color-schemes/*.colors` ci sono 10 schemi colore di Plasma, uno chiaro e
  uno scuro per ciascuna delle 5 palette.
- In `konsole/*.colorscheme` ci sono 10 schemi colore del terminale Konsole, con
  gli stessi nomi (per esempio `TumasITScuro`). Fondo e testo vengono dalla
  palette. I colori ANSI normali usano in modo predefinito i ruoli `errore` per
  il rosso, `successo` per il verde, `avviso` per il giallo, `terziario` per il
  blu, `secondario` per il magenta e `accento` per il ciano. Nero e bianco
  dipendono dalla variante. La tabella facoltativa `[<variante>.ansi]` può
  sostituire singoli colori normali e `[<variante>.ansi_intensi]` può sostituire
  singoli colori intensi. Entrambe accettano le chiavi `nero`, `rosso`, `verde`,
  `giallo`, `blu`, `magenta`, `ciano` e `bianco`, con valori `#RRGGBB`.
  I colori deboli e gli intensi senza un valore esplicito si calcolano dai
  normali finali, salvo il nero e il bianco intensi che mantengono le regole
  predefinite della variante. Gli otto colori normali finali devono essere
  distinti anche se scritti con maiuscole e minuscole diverse.
- `wallpapers/<Nome>/`: pacchetti sfondo di Plasma, con le immagini chiare
  (`images/`) e scure (`images_dark/`). Plasma sceglie quelle giuste in base
  allo schema colori. In ogni cartella ci sono:
  - `3840x2160.png`, l'immagine 4K del desktop;
  - `5120x2880.jxl` e `1440x2960.jxl`, in JPEG XL, per lo sfondo di Plasma
    Setup al primo avvio: cerca proprio questi nomi nel pacchetto `Default`,
    che in Tumas OS punta a Tumas IT. La versione verticale è il ritaglio
    centrale della stessa composizione. Plasma può usarle anche per il
    desktop, sugli schermi 5K o verticali: sceglie l'immagine più adatta
    allo schermo;
- `palettes.json`: riepilogo per gli strumenti Tumas;
- `sistema/<id>/` e `sistema/temi.json`: grafica di sistema (vedi sopra).

`tumas-image` esegue gli stessi script durante la costruzione del sistema.

## Fonti e licenze

- **Loghi** (`logos/`, `icons/`): marchi di Tumas, tutti i diritti riservati.
  Provengono da:
  - tumas.it: `/assets/loghi/concept-logot.it-rosa.png` e `/assets/loghi/t.it-anim.webp`;
  - tumas.org: `/assets/tumas-foundation.png` e `/icon.png`;
  - tumas.net: `/icon.svg`.
- **Public Sans** v2.001: [uswds/public-sans](https://github.com/uswds/public-sans),
  licenza SIL Open Font License 1.1 (`fonts/public-sans/OFL.txt`).
- **`Splash.qml`**, scritto da `genera-sistema.py`: adattato dallo splash Breeze
  di KDE Plasma (© 2014 Marco Martin), licenza GPL-2.0-or-later. L'intestazione
  SPDX è nel file generato.
- **Palette, sfondi e script**: repository privato fino a Tumas OS 1.0. Alla 1.0
  è prevista la licenza CC BY-SA 4.0 per la grafica e GPL-3.0 per gli script.
  I loghi restano esclusi, perché sono marchi.
