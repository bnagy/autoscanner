# Data

No corpus data is in this repository. This note records what each input is, where it came
from, how it was obtained, and what may be done with it.

## pedecerto scansions — `datasets/` (gitignored)

Official bulk archive, "Scarica tutte le scansioni": <https://www.pedecerto.eu/allpedecertoscans.zip>.
Downloaded 2026-11-29 from the site's own download link, so that no per-work scripting is
needed; the site forbids automatic capture without the editorial board's agreement.

| | |
|---|---|
| archive | `datasets/allpedecertoscans.zip`, 12,019,593 bytes |
| sha256 | `5c3da970de654dec3c12604c3e1c7ac9cdc669af88141c2fadbbeacb43bcc7a3` |
| upstream Last-Modified | 2025-08-18 |
| extracted | `datasets/allpedecertoscans/`, 464 XML files, 86 MB |

Inventory counted 2026-11-29:

- 300,219 verse lines, 1,623,536 words;
- every one of the 464 files carries
  `<rights><licence>https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode</licence></rights>`;
- every line uses `meter=`; none uses `metre=`;
- unscannable lines are `pattern="not scanned"` (6,705 of them); there are no
  `pattern="corrupt"` lines;
- the `<resp>` block in each file names Udine, Ca' Foscari, and four people — use it for
  citation.

**Licence: CC-BY-NC-ND-4.0.** Non-commercial; verbatim copies may be shared with
attribution, but adapted material may not be distributed. A lexicon, a set of meter
templates, or per-syllable training data mined from these scansions is adapted material, so
none of it can be published. This copy is for local research use only: never committed,
never published in derived form. Aggregate results and short attributed quotations are
fine.

The 2022 copies bundled in `/Users/ben/code/mqdq-parser/mqdq/` are a subset (8 files,
62,954 lines) and differ from this export: no `<resp>` or `<rights>` block, `metre=` rather
than `meter=`, and `pattern="corrupt"` rather than `pattern="not scanned"`.

## Lewis & Short, Perseus edition — `datasets/perseus-ls/` (gitignored)

The Latin dictionary used for vowel quantity (ADR 0004), from the Perseus Digital Library's
`PerseusDL/lexica` repository:
<https://raw.githubusercontent.com/PerseusDL/lexica/master/CTS_XML_TEI/perseus/pdllex/lat/ls/lat.ls.perseus-eng1.xml>.
Downloaded 2026-11-30; the text is Lewis & Short, *A Latin Dictionary* (Oxford, 1879), public
domain, and the Perseus encoding is CC-BY-SA-4.0.

| | |
|---|---|
| file | `datasets/perseus-ls/lat.ls.perseus-eng1.xml`, 77,249,035 bytes |
| sha256 | `421782f2b444f2705077745e7b0455314bb0ebaee3d66acf0110f88e4b5a121c` |
| entries | 51,596 `<entryFree>`; 71,910 Latin `<orth>` headwords, 58,027 of them marked |

Headwords carry both lengths, macra and breves: the entry for *bucina* prints `būcĭna`, and
others print `ăbȳdos` and `ăchaemĕnĭus`. A macron states a long vowel, a breve a short one, and an unmarked
vowel states nothing. 1,593 of the corpus's 24,329 otherwise silent keys are covered, 1,404 of
them with a mark.

The same data underlies Logeion (<https://logeion.uchicago.edu/>), whose backend stores the
marked spelling beside the stripped lemma; the repository at
<https://github.com/logeion/logeion-backend> documents the parsing conventions and was what
identified this source.

## Collatinus — external GPLv3 tool (not in this repository)

Collatinus is an external Latin lemmatizer and scansion engine used as a live optional source
(ADR 0015). Its source, data and build products remain outside this repository, in a separate
GitHub fork of `biblissima/collatinus` at
<https://github.com/bnagy/collatinus>, branch `Daemon`. The fork carries the GNU GPL v3 licence and
the `collatinus-lookup` command-line target that the reader calls over stdin/stdout JSON lines; it
also records the macOS build used to verify the tool.

No Collatinus source, binary, lexicon output or other derived material is committed here. Runs
that pass `--collatinus-lookup PATH` query the external process at run time, and the result is not
written to an artefact; the bundled Wiktionary and Lewis & Short artifact remains the only
committed-source lexicon input.

## hypotactic corpus — not in this repository

The 2026 JSON export at
`/Users/ben/code/syntax-danger-paper/hypotactic_data_6_17_2025/`: 27 author files, 183,160
lines (140,526 classical, 42,634 drama). Each file declares
`"licence": "https://creativecommons.org/licenses/by-sa/4.0/"` with scansion credit to
David Chamberlain, so artefacts derived from it are published under CC-BY-SA-4.0.

## Rules

- Nothing under `datasets/` is committed; the directory is in `.gitignore`.
- Corpus material is never edited in place: keep the archive and the extracted tree exactly
  as downloaded, so provenance stays auditable.
- Any published derived artefact states which corpus it came from and under which licence.
