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

## hypotactic corpus — not in this repository

The 2026 JSON export at
`/Users/ben/code/syntax-danger-paper/hypotactic_data_6_17_2025/`: 27 author files, 183,160
lines (140,526 classical, 42,634 drama). Each file declares
`"licence": "https://creativecommons.org/licenses/by-sa/4.0/"` with scansion credit to
David Chamberlain. He has confirmed in correspondence that the work is independent and that
the licence means what it says, so artefacts mined from this corpus may be published under
CC-BY-SA-4.0.

## Rules

- Nothing under `datasets/` is committed; the directory is in `.gitignore`.
- Corpus material is never edited in place: keep the archive and the extracted tree exactly
  as downloaded, so provenance stays auditable.
- Any published derived artefact states which corpus it came from and under which licence.
