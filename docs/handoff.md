# Handoff — state at the end of 2026-12-01

Written for the next session, which starts without the conversation that produced this. The work is on
the branch `scanning-experiments`, which exists so that scanning approaches can be explored without
the design-note gate that `main` keeps.

## Where things stand

**M2 is signed off.** The gate figures are recorded in [`design/m2-quantity.md`](design/m2-quantity.md)
§10 and the sign-off is in that note's status line. `main` is clean at `b23d7ef` with 202 tests and the
four gates green.

**M3 has a draft note that is deliberately floating.** [`design/m3-meters.md`](design/m3-meters.md)
proposes a single type — a named definition with patterns over positions (`S`, `w`, `x`) and references
(`@name`) — so that feet, metra, colons, lines and stanzas are the same machinery at different scales,
with the level derived from how many line ends a definition expands to. It also proposes the metronome
rendering (`S`, `w`, `.` for a word break, `|` for a line end) paired with a per-syllable event list,
because the string is portable and the Latin phenomena are not. The project lead has not signed it off
and said it should float until the experiments produce evidence.

**The scanning experiment now has a scanner.** `spike/hexameter.py` composes the lattice with the
hexameter template, and `spike/scan_aeneid.py` runs it over the whole Aeneid and measures the result
against gold and against pedecerto. On all 9,896 lines it agrees with gold about the weight sequence
on 86.22% of lines and with pedecerto on 85.75%, counting the line-final anceps as free, and every
line it claims to have scanned is a legal hexameter. The two oracles agree with each other on 98.87%
of lines, so the ceiling is high and the remaining gap is the scanner's. The numbers, the price
experiments and the error taxonomy are in [`design/spike-report.md`](design/spike-report.md).

**A thousand mined counts are worth more than every price.** [`design/m3-counts.md`](design/m3-counts.md)
records the syllable count the corpus uses each hard form with, for forms whose letters leave the count
open. A thousand of them, mined from everything except the Aeneid and entering the decoder as a price
rather than a filter, raise agreement to 87.96% with gold and 87.44% with pedecerto, fixing 176 lines
and breaking 8. The artefact is 86 KB, built in sixteen seconds by `autoscanner mine-scan-counts`, and
the counts are knowledge about a word rather than a preference about readings, so they belong beside
the lexicon rather than among the decoder's costs.

**Two findings from that run bear on M3.** The first is that the interface between lattice and decoder
has to expose three things rather than one: a word's last weight is left open for the line to settle,
whether the next word leaves a syllable behind changes that weight, and `quantity.weightings` does not
add `Division.cost` to a weighting, so a decoder that takes `Weighting.cost` alone is reading an
incomplete price. The second is that the template is a weak constraint — thirteen syllables are as
legal as seventeen — so cost is what protects a syllable count, which is why the scanner's own prices
for a glide and a joined vowel move 63 lines in one book.

**An earlier measurement stands as the motivation, and it is still in the note.** `spike/oracle_budget.py`
shows that the cheapest word-level reading produces a legal hexameter for one line in fifteen, against
gold's own answer scoring 100%, because nothing at the word level prefers `no|wa` to `no|ua`. That is
M2's claim that division and weight must be chosen together, priced.

**A notes-only proposal records the next idea.** [`design/licences.md`](design/licences.md) proposes a
licence ledger per line (which reading the meter overruled, and at what cost), affordance profiles
aggregated by lemma, a four-mark confidence scale, and the loop by which a named phenomenon such as
iambic shortening could be induced from anomalies rather than taken from a handbook. It is not
scheduled and nothing implements it.

## What to build next

1. **The caesura test.** Pedecerto's `wb` codes make the elided `-que` claim testable: whether a
   standard elision removes the word break a caesura needs, and whether an elided `-que` leaves it
   standing. The scanner's records already carry the break each elision stood at, so this is an
   analysis of the JSONL rather than new scanning.
2. **The residue the counts cannot reach**: 183 failing lines whose forms appear nowhere else in the
   corpus are Greek names and rare compounds (`Trīnacriī`, `Anchīsiadēs`, `Mnēsthea`, `Euandrus`,
   `Euryale`, `Typhōia`). The routes are a lemma-level record, the morphology fallback, or a stated
   rule about names, and each needs a design note before it is built.
3. **The hard regime**, on iambic senarius and trochaic septenarius, where resolution, iambic shortening
   and hiatus all operate: the same scanner should fail in ways that name the phonology it lacks, which
   is the evidence M5 and the licences proposal both need.
4. **The licence ledger**, if the project lead wants it, since the data is already in memory at the
   moment a line is scanned.

## Traps this session found

- **The cheapest division is not the scanning division.** A word-level analysis chosen without the line
  scans a hexameter one time in fifteen.
- **`quantity.weightings` omits `Division.cost`.** A joined nucleus and a consonantal `u` or `i` both
  arrive free unless the decoder adds the division's own price.
- **The template admits thirteen syllables as readily as seventeen**, so nothing but cost stops a
  scanner shrinking a line. Book 1 moves from 57.80% to 83.33% of lines on the price of one glide.
- **M2 weights no word-final syllable**, because its weight depends on the next word's onset. The
  scanner leaves the last weight open and settles it against the next word, which is the interface that
  has to be made explicit.
- **A word-final consonant before a vowel usually resyllabifies, and not always.** Measured against
  gold: `b`, `l`, `r` and `t` end light far more often than heavy, `x` never does, and `c`, `n` and `s`
  are divided. A final `-m` cannot open the next syllable at all.
- **An `est` after an elidable word is prodelided, but the reading is not uniquely determined**: the
  standard elision of the host gives the same weights and the same count, so only the bookkeeping
  distinguishes them, and gold's is a third convention.
- **A line with no parse has no reading.** Its record says so (`"path": false`, `"chosen": false`),
  because the alternative is a per-word list that looks like a scansion and is not one.
- **A division carries its resolution** (`Division.roles`), because a glide and a diphthong share the
  same cuts and the lattice keeps only the cheaper reading.
- **`nova` is `no|ua` at cost 0** and `no|wa` is what a hexameter needs. Keep the word as a fixture.
- **`v` and `j` occupy normalised vowel slots with no evidence in them** (ADR 0008), so a reading always
  aligns with its key.
- **The `wb` letters are the gendered vocabulary** the project refuses: `F` is the break after the breve
  and `M` the break after the longum, which is the opposite of what the names suggest.

## Working notes

- Four gates before any commit, on either branch: `ruff check .`, `mypy`, `pydoclint src`, `pytest`.
- The artefacts the spikes use live in `/tmp` and do not survive. Rebuild them with:
  `autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out /tmp/autoscan-gold2`
  and `autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite --lewis-short datasets/perseus-ls/lat.ls.perseus-eng1.xml --out /tmp/autoscan-lexicon-full`
  (about a minute, 1,095,088 keys, sha256 `a5c0b109…`). The morphology artefact is only needed for the
  M2 gate, not for scanning.
- The scanner runs in about 35 seconds over the Aeneid:
  `/Users/ben/venv/py314/bin/python spike/scan_aeneid.py --counts artefacts/counts-aeneid`, which
  writes one JSONL record per line to `artefacts/aeneid-scan.jsonl` and prints the line-level
  summary. `--book`, `--limit`, `--glide-i`, `--glide-u`, `--join` and `--count-penalty` set the
  run and the prices.
- The gap report is `spike/mismatches.py`, which writes `artefacts/aeneid-gaps.txt`: a summary of
  the whole run and then one aligned block per line showing the scanner, gold and pedecerto mark by
  mark. `--limit` and `--kind {both,gold,ped,neither}` choose how many lines and which kind of
  disagreement. Everything under `artefacts/` is gitignored, because a report quotes pedecerto line
  by line and its licence forbids publishing anything derived from it.
- The names artefact is produced by `spike/mine_names.py`, which runs both passes and writes both
  files in one command. The Latin pass takes the forms a mid-line capital proposes; the Greek pass
  takes the forms that look borrowed, which `counts.looks_greek` decides from a `y`, an opening `eu`,
  or one of the onsets `ch`, `th`, `ph`, `rh`, `mn`, `pt`, `ps`, whether or not their letters leave
  the count open. Merging the two by key, keeping the better-attested entry, gives 7,846 forms, and
  `lemmas.jsonl` beside them groups those forms under the lemma the lexicon gives, with the corpus's
  division kept as printed so that `v` and `u` stay apart: `Euander` divides `E|van|der` and `Eurus`
  divides `Eu|rus`, which is the whole of what a borrowed name's scansion has to say and the reason
  a class rule about Greek diphthongs was wrong. That is 3,712 lemmas over 116,042 tokens, and
  scanning the Aeneid against the artefact gives 9,755 lines agreeing with gold and 9,684 with
  pedecerto, against 9,746 and 9,673 for the counts artefact alone, measured 2026-12-01.

- Readings the rules cannot produce are kept as knowledge in
  `knowledge/syllabify/compressions.toml`, each with the count that supports it: `dehinc` scanned as
  one syllable is the first. A compression is offered only on a second pass, after every ordinary
  reading of the line has failed to fill the meter, and each line it rescues names the word and the
  licence in the scan record and in the gap report, so that the tricks stay countable and rare.

- The counts artefact is built with
  `autoscanner mine-scan-counts --artefact /tmp/autoscan-gold2 --out artefacts/counts-aeneid --split training --exclude Vergil/Aeneid --minimum-tokens 1 --share 0.9 --limit 100000`,
  which takes sixteen seconds and keeps 34,527 forms covering 259,735 of the corpus's 268,761 hard
  tokens. Leaving the scanned work out of the mining is what makes the figure a measurement rather
  than a restatement. The floor is one token and the share is 90% because the artefact is evidence
  about the whole vocabulary rather than a list of curiosities, and because lowering it pays: on the
  Aeneid, a twenty-token floor at 95% agrees with gold on 96.65% of lines, five tokens at 90% on
  96.92, three on 97.06, two on 97.10 and one on 97.24, measured 2026-12-01. The limit is set high
  because the criteria already choose the forms, and the default of a thousand silently truncated the
  list.

- The M3 meters note lists five questions in §10 that are still unanswered: whether a stanza is matched
  as a unit, whether definitions ever take parameters, whether the event list is complete, whether `.`
  is emitted after every word, and whether a matcher may see anceps in its input.

