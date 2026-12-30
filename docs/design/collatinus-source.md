# Collatinus as a live lexicon source

**Status:** implemented for the `collatinus-test` branch, 2026-12-30

## 1. Purpose

The project has two bundled lexical sources, Wiktionary and Lewis & Short, combined into one
generated artefact. Collatinus covers additional inflected forms through its lemma and model
lexicon, but it is a GPLv3 program and its data cannot be copied into this repository or published
as a derived artefact. This design adds Collatinus as an optional live source at arm's length: an
external command-line process is queried when a run asks for a form, and its answers are converted
into the same `Reading` records the bundled artefact uses.

## 2. Interface

The adapter lives in `spike/collatinus_source.py` and has no GPL code or data of its own.

- `CollatinusLexicon(executable, *, data=None)` starts the external
  `collatinus-lookup --stream` process lazily and exposes `readings(key)`, `entries` and `close()`.
  `entries` is empty because a live process cannot be enumerated; the reader's clitic index falls
  back to `readings` for host forms.
- `WithCollatinus(inner, collatinus)` exposes the bundled lexicon's entries and returns the bundled
  readings followed by the live Collatinus readings for each key.
- `form_length_options(form)` converts a marked Collatinus form into the vowel-length tuples it
  licenses. A vowel marked with both a macron and a breve yields both lengths; a diphthong is
  stored as two short slots, as the project's lexicon convention requires; a consonantal `j` or
  `v` slot remains unknown because the division decides its role.
- `readings_from_lookup(record)` groups analyses by lemma, part of speech and length tuple and
  returns `Reading` objects whose `source` is `collatinus`.
- `default_lookup()` returns the executable a scan uses when none was named: the
  `COLLATINUS_LOOKUP` environment variable, then `collatinus-lookup` on PATH, then the sibling
  checkouts `collatinus-bnagy` and `collatinus` beside this repository, accepting only an
  executable file.
- `scan_poems.py` exposes `--collatinus-lookup PATH`; `ReaderSettings.collatinus_lookup` carries
  the path into `reader()`, which wraps the loaded artefact with `WithCollatinus`. When no path is
  given, `reader.settings_for` resolves `default_lookup()` unless the run passes
  `--without collatinus`.
- `quantity.rank_of` returns 3 for a Collatinus reading, 0 for Wiktionary and 1 for Lewis & Short.

The external process protocol is one normalised word per line on standard input and one compact
JSON object per line on standard output, with a flush after every answer. Nothing is written to
disk and the process is kept for one reader's lifetime.

## 3. Invariants

- When a lookup executable is discoverable, the default scan includes the live source; when none
  is found, the reader loads the bundled artefact exactly as before.
- `--without collatinus` leaves the live source out even when an executable is discoverable.
- A bundled reading keeps its source and rank; the live source adds readings rather than replacing
  them.
- The live source is queried only for a normalised form, and the process is started only when the
  first lookup arrives.
- A failed start or an early process exit raises `RuntimeError` rather than silently returning a
  miss.
- No Collatinus source, compiled binary or generated cache is stored in this repository.

## 4. Algorithm

`CollatinusLexicon.readings` sends a key to `collatinus-lookup --stream` and parses the returned
`analyses`. Each analysis supplies a marked `form`, a `lemma_key` and a part-of-speech code;
`form_length_options` splits the form into vowel slots, handles the stacked marks and diphthongs,
and `readings_from_lookup` groups the results. `WithCollatinus` returns the union of bundled and
live readings, leaving `quantity.rank_of` to price the sources.

## 5. Failure modes

A missing or non-executable lookup path raises `RuntimeError` on the first lookup. An invalid
default candidate is skipped in favour of the next candidate, and a scan with none runs without
Collatinus. A process that closes its pipes or exits before answering raises `RuntimeError`. An
unknown word returns an empty reading tuple; a malformed JSON line is not hidden. The lookup data
directory defaults to the tool's own `bin/data` beside the executable and can be overridden with
the adapter's `data` argument.

## 6. Test plan

`tests/test_collatinus_source.py` checks the mark conversion, common-mark expansion, lookup
grouping, the streaming protocol against a fake executable, the default discovery through
`COLLATINUS_LOOKUP`, the `collatinus` skip option, and the union of bundled and live readings
without needing Collatinus installed. `tests/test_quantity.py` checks the rank of 3. The full
18-scan measurement was run on 2026-12-30: the baseline bundled lexicon agrees with gold on 23,716
lines and the lexicon plus live Collatinus at cost 3 agrees on 23,724, a net gain of 8 lines.
