# Collatinus as a live weight-reading source

**Status:** implemented for the `horace` branch, 2026-12-30

## 1. Purpose

The project has two bundled lexical sources, Wiktionary and Lewis & Short, combined into one
generated artefact whose readings state native vowel lengths. Collatinus covers additional
inflected forms, but it is a GPLv3 program whose data cannot be copied into this repository, and
its marked forms state **syllable weights** after its own prosodic rules rather than native vowel
lengths: it prints `tērra` for `terra` because the first syllable is heavy by position, and `mōllis`
for `mollis` for the same reason. This design adds Collatinus at arm's length as a live source of
`WeightReading` records, separate from the length lexicon, so its post-prosodic word scansions are
offered as their own alternatives instead of being mistaken for new vowel lengths.

## 2. Interface

The adapter lives in `spike/collatinus_source.py` and has no GPL code or data of its own.

- `WeightReading` in `autoscanner.quantity` carries a lemma, part of speech, weight tuple, source,
evidence and cost. `quantity.rank_of` gives a Collatinus reading rank 3, behind Wiktionary at 0
and Lewis & Short at 1.
- `CollatinusLexicon(executable, *, data=None)` starts the external
  `collatinus-lookup --stream` process lazily and exposes `readings(key)`, `entries` and `close()`.
  `entries` is empty because a live process cannot be enumerated.
- `form_weight_options(form)` converts a marked Collatinus form into the syllable-weight tuples it
  licenses. A diphthong's two letters are one heavy syllable; a vowel marked with both a macron and
  a breve yields both weights; consonantal `v`, `j`, the `u` of `qu` and `ў` are not vowel slots.
- `readings_from_lookup(record)` groups analyses by lemma, part of speech and weight tuple and
  returns `WeightReading` objects whose source is `collatinus`.
- `default_lookup()` returns the executable a scan uses when none was named: the
  `COLLATINUS_LOOKUP` environment variable, then `collatinus-lookup` on PATH, then the sibling
  checkouts `collatinus-bnagy` and `collatinus` beside this repository, accepting only an
  executable file.
- `scan_poems.py` exposes `--collatinus-lookup PATH`; `ReaderSettings.collatinus_lookup` carries
  the path into `reader()`, which builds a separate `weight_source` and passes it to `Reader`.
  When no path is given, `reader.settings_for` resolves `default_lookup()` unless the run passes
  `--without collatinus`.

The external process protocol is one normalised word per line on standard input and one compact
JSON object per line on standard output, with a flush after every answer. Nothing is written to
disk and the process is kept for one reader's lifetime.

## 3. Invariants

- Collatinus supplies weight readings only; it never adds a vowel-length `Reading` to the lexicon
  layer, so its positional macrons cannot become phantom long vowels or alter `LemmaFinalLexicon`.
- When a lookup executable is discoverable, the default scan includes the live source; when none
  is found, the reader loads the bundled artefact exactly as before.
- `--without collatinus` leaves the live source out even when an executable is discoverable.
- A weight reading matches a division only when its syllable count matches; its syllables carry the
  stated weights while their nuclei keep unknown lengths, and the last syllable's stated weight is
  honoured only when the line's position rules leave that weight open.
- A failed start or an early process exit raises `RuntimeError` rather than silently returning a
  miss; no Collatinus source, binary or generated cache is stored in this repository.

## 4. Algorithm

`CollatinusLexicon.readings` sends a key to `collatinus-lookup --stream` and parses the returned
`analyses`. Each analysis supplies a marked `form`, a `lemma_key` and a part-of-speech code;
`form_weight_options` groups the marked vowels into syllable-weight patterns, and
`readings_from_lookup` groups the results. In `Reader.readings`, a weight reading whose syllable
count matches a division needs the division's template, replaces its syllable weights and sets its
cost to rank 3; `_plain` uses the stated final weight when `weight_options` allows it and otherwise
keeps the position rule. Weight readings pay no silence charge because they speak for their word.

## 5. Failure modes

A missing or non-executable lookup path raises `RuntimeError` on the first lookup. An invalid
default candidate is skipped in favour of the next candidate, and a scan with none runs without
Collatinus. A process that closes its pipes or exits before answering raises `RuntimeError`. An
unknown word or a marked form with an unmarked single vowel yields no weight reading; a malformed
JSON line is not hidden. The lookup data directory defaults to the tool's own `bin/data` beside the
executable and can be overridden with the adapter's `data` argument.

## 6. Test plan

`tests/test_collatinus_source.py` checks the weight conversion, common-mark expansion, lookup
grouping, the streaming protocol against a fake executable, the reader's weight-reading options and
final-weight preference, the default discovery through `COLLATINUS_LOOKUP`, and the `collatinus`
skip option without needing Collatinus installed. `tests/test_quantity.py` checks the rank of 3.
With the weight source, the iambic-strophe scan agrees with gold on 352 of 366 lines; without it,
the bundled scan reproduces the baseline exactly.
