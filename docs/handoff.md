# Handoff — state at the end of 2026-12-03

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
against gold and against pedecerto. On all 9,896 lines it reports 9,823 as scanned, 15 as
hypermetric, 57 as fragments and 1 as unscannable, and it agrees with gold about the weight sequence
on 9,826 lines, 99.29%, and with pedecerto on 9,741, 98.43%, counting the line-final anceps as free.
A further 33 lines differ from gold only by a division the corpus reads either way, by a macron gold
prints and we do not, or by the syllable a hypermetric verse hands to the next, and forgiving those
brings the gold figure to 9,859, 99.63%; the gap report prints both figures with the forgiven rows
visible rather than folded silently into either side. Of the 37 lines that disagree still, 8 are
supported by pedecerto and 29 by neither oracle. The two oracles agree with each other on 98.87% of
lines, so the ceiling is high and what remains is the scanner's. The numbers, the price experiments
and the error taxonomy are in [`design/spike-report.md`](design/spike-report.md), which now also says
which artefacts hold the word each line diverges at.

**The counts artefact is the whole hard vocabulary, and it now supplies two kinds of evidence.**
[`design/m3-counts.md`](design/m3-counts.md)
records the syllable count the corpus uses each hard form with, for forms whose letters leave the count
open. Mined from everything except the Aeneid it keeps 34,527 forms over 259,735 of the corpus's
268,761 hard tokens, and enters the decoder as a price rather than a filter. Raising that price from
ten to forty, where it saturates, is worth 75 lines on its own: ten agrees with gold on 9,738 lines,
twenty on 9,812, forty on 9,813 and eighty on 9,813, and pedecerto gives 9,656, 9,728, 9,730 and
9,730 over the same runs. The counts are knowledge
about a word rather than a preference about readings, so they belong beside the lexicon rather than
among the decoder's costs.

**The division the artefact records is now read, and it is the only phonotactic evidence learned from
the whole corpus.** Each entry carries the division the corpus uses the form with, and until
2026-12-02 only the count was consumed. A boundary that the corpus draws elsewhere now costs four,
which is the last price at which both oracles improve together: gold agreement is 9,769 lines with it
off, 9,777 at four and at ten, and 9,778 at twenty and forty, while pedecerto gives 9,694, 9,703,
9,703, 9,702 and 9,702 over the same runs. The number of Aeneid tokens divided where the artefact
divides them elsewhere falls from 424 to 18. The case behind it is `puluis`, which the corpus divides
`pul|vis` in thirty of thirty tokens outside the Aeneid and which the lattice was reading `pu|luis`,
because a division that makes the `u` a consonant could not use the lexicon's entry while one that
made it a vowel could.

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

**This session closed the word-final question by ruling, and the ruling cost three lines.** A doubled
letter now counts its two sounds in the syllable it sits in and the one it heads, and no further:
`closing` keeps `x` and `z` at two for a coda (8,822 tokens of 8,851 weigh the syllable before an
internal `x` heavy) while `opening` counts every onset by the letters written, so `a|xis` is light and
`SyllableRules.doubles` is gone, the `[[double]]` entries retired with it. A word break goes one step
further: no combination of consonants at a word-initial position lengthens the syllable before it any
further than a single stop would, so the run that opens the next word counts one at most
(`weight_options(..., break_after=True)`), while a single one still counts, because a coda consonant
needs a consonant after it to stay in the coda: `nōmen iit` is light on `men`, `-n b-` heavy. The two
rules fix 2.411, 3.270 and 8.14 and 11.309, and lose `gāza`, `omnīs exit`, `āvēxēre` and `Leucaspim`;
by the count of agreement they are a wash on gold and +2 on pedecerto, and the unscannable lines fall
from two to one.

**The next move is item 8.** Both remaining questions this session raised — 4.345 `Grȳnēus` and 4.76
`mediāque` — turn out to be about how much evidence a count carries, not about how a syllable divides:
two tokens earn the same forty as two hundred, and a mark the corpus prints in its division is thrown
away by `_recorded_cuts`. A price on two adjacent heavy open short-vowel syllables was argued and
measured first and moves nothing at any price, so it is recorded as an inert price rather than left as
a rule.

## What to build next

1. **Consume the lemma list at scan time.** `artefacts/names-aeneid/lemmas.jsonl` now carries 3,712
   lemmas over 116,042 tokens, each with the corpus's division, and the scanner still consults forms
   only. A token the artefacts do not hold should reach its lemma through the recorded forms and
   inherit their scansion, which is the route to an inflection the corpus never shows. The gap report
   now counts how many lines turn on just such a token: 5 of the 6 syllable-count differences, and
   5 of the 7 word-final ones, diverge at a word neither artefact holds. It needs its own tests and
   its own measurement, and it is the largest single piece left.
2. **The cluster weights inside a word.** `Dardanidae` is `SSSS` where gold has `SwwS`, `sacra` and
   `quidve` and `magna` are heavy where gold makes them light: the rule that counts the coda with the
   next onset is too generous where the cluster is a stop and a liquid, or where a single coda
   consonant meets a word boundary. Nine of the remaining lines differ first inside a word, and 5 of
   those 9 diverge at a word the artefacts do hold, so this is a rule to correct rather than
   evidence to acquire.
3. **The nucleus closure.** The profile lists five two-letter nuclei, and the grouping code will chain
   joins into a three-letter one: `mōlīrīve` comes out `mo|lir|iue` at a cost of nineteen. A nucleus
   is a listed nucleus or a single vowel, and nothing longer — one condition where the groupings are
   built, and no phonotactic inventory needed.
4. **The caesura test.** Pedecerto's `wb` codes make the elided `-que` claim testable: whether a
   standard elision removes the word break a caesura needs, and whether an elided `-que` leaves it
   standing. The scanner's records already carry the break each elision stood at, so this is an
   analysis of the JSONL rather than new scanning.
5. **The hard regime**, on iambic senarius and trochaic septenarius, where resolution, iambic shortening
   and hiatus all operate: the same scanner should fail in ways that name the phonology it lacks, which
   is the evidence M5 and the licences proposal both need.
6. **The licence ledger**, if the project lead wants it, since the data is already in memory at the
   moment a line is scanned.
7. **A fitted profile per work**, knowingly over-fitted on the work it describes and recorded with the
   procedure that found it, so that a Vergil profile and an Ovid profile can be compared and the
   difference read as evidence about style. It is a branch project rather than a milestone, because
   the profile is not a claim about Latin; [`ideas/profile-fits.md`](ideas/profile-fits.md) states the
   method, the pairs that interact and what an unattended night's run needs. It is scheduled after the
   gap-report cycle, not before it.
8. **The count price and the tokens behind it.** The count price is forty whether the count rests on
   two tokens or two hundred, so a form the corpus barely attests can override a live pattern and both
   oracles: `Grȳnēus` (4.345) is held as two syllables over two tokens and we take `gry|neus` where
   gold and pedecerto have `Grȳ|nē|us`, against a medial `eu` that the corpus splits 86% of the time,
   and `media` (4.76) is held at four syllables as `me|di|ā|que` and we read the name `Mē|dī|a` with a
   short `a`. Two ways to price it: a minimum-token floor in the artefact, or a price that scales with
   the tokens a count rests on, the second keeping the evidence and merely ranking it. The ladder that
   set forty is the model for measuring either.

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
- **The printed `j` is never evidence.** The orthography folds it to `i` with the `v`, and getting a
  consonantal `i` right must come from the division, the counts or the lexicon. A reading that leans
  on how a text spells `j` is wrong even when it scans, and the corpus writes both.
- **A price saturates, and a filter is not needed to find where.** The count penalty was worth 71
  lines between ten and twenty and nothing between forty and eighty, which is how the constant is now
  set: the ladder is the argument, not the intuition that a contradiction should be expensive.
- **A hypermetric line is only hypermetric if its last syllable can run on.** `fātur:` cannot shed
  `tur`, because `r` closes it, so the pass that boxes a syllable out of the template must check that
  the syllable ends in a vowel or `m`. The report also cannot credit a hypermetric line position by
  position, since it carries one syllable fewer than the oracle; those lines are forgiven instead.
- **Forgiving is not agreeing, and the report keeps them apart.** A line is forgiven when its only
  difference is one vowel pair the corpus divides either way (and not a listed diphthong), or a macron
  the oracle prints and we do not, or the syllable a hypermetric line hands on. The count of forgiven
  lines is printed beside the count of agreements so that the headline can be read either way.
- **A lexicon entry states one length per vowel letter, and a division may spend them differently.**
  `puluis` arrives with three lengths because normalisation folds the printed `v` into a vowel letter,
  so `quantity.weightings` rejects that entry for any division that makes the letter a consonant, and
  only the divisions that keep it a vowel can use the evidence. Until the slots are aligned by
  position rather than by count, the artefact's recorded division is what protects such a form, and
  the price on that division is load-bearing rather than decorative.
- **A summary that forgives a line must forgive it everywhere it asks.** The report counted a line into
  `error` on `gold_ok` alone while counting it into `agree_gold` on `gold_ok or forgiven`, so 35
  forgiven lines were reported twice and the headline claimed 127 lines that no oracle supported where
  the true number is 92. The five cells now partition the lines and the total is printed under them,
  because an arithmetic slip in a summary reads exactly like a fact about the scan.
- **The `wb` letters are the gendered vocabulary** the project refuses: `F` is the break after the breve
  and `M` the break after the longum, which is the opposite of what the names suggest.
- **A price can be right and inert.** A price on two adjacent heavy open short-vowel syllables was
  argued from the corpus — the shape is 68 tokens of 140,155 outside the Aeneid and 0 of 8,503 in it —
  and run at 0, 1, 2, 4, 8, 16, 20 and 40 it moves no line of the Aeneid at any price, because no
  reading in the work has the shape. A ladder that moves nothing is a fact about the work rather than a
  failure of the price, and the two lines that prompted it, 4.345 and 4.76, turn on the count price and
  the macra instead (item 8 above).
- **A template's foot bounds were recovered from the weights, and ran past the end of a line whose
  final syllable is light.** `_boundaries` assumed the last foot always cost two positions, so a
  seventeen-syllable line ending in `w` was given an eighteenth and its last syllable fell outside
  the sixth foot: 391 Aeneid lines were labelled with a foot that does not exist. Reading the meter
  from `knowledge/meters/latin.toml` bounded the feet while expanding the shape, which fixed the
  labels and left every accuracy figure unchanged.
- **A caesura price cannot separate readings that both make the caesura.** 3.211 is `S S S` where gold
  has `S w w` and both readings break a syllable into the third foot, so the charge falls on both
  equally and the choice stays where it was. Whatever decides that line, it is not the caesura.

## Working notes

- Four gates before any commit, on either branch: `ruff check .`, `mypy`, `pydoclint src`, `pytest`.
- The artefacts the spikes read live under `artefacts/`, which is gitignored, so a fresh clone has to
  build them. Rebuild them with:
  `autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out artefacts/gold`
  and `autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite --lewis-short datasets/perseus-ls/lat.ls.perseus-eng1.xml --out artefacts/lexicon`
  (about a minute, 1,095,088 keys, sha256 `a5c0b109…`). The morphology artefact is only needed for the
  M2 gate, not for scanning.
- The scanner runs in about 35 seconds over the Aeneid:
  `/Users/ben/venv/py314/bin/python spike/scan_aeneid.py --counts artefacts/counts-aeneid --names artefacts/names-aeneid --nuclei artefacts/nuclei-corpus --clusters artefacts/clusters-corpus`,
  which writes one JSONL record per line to `artefacts/aeneid-scan.jsonl`, writes the run's price table
  and evidence directories to `artefacts/aeneid-scan.meta.json` beside it, and prints the line-level
  summary. All four evidence directories are needed for the figures in this note; the counts artefact
  alone gives 9,755 lines with gold and 9,680 with pedecerto, and the names artefact adds twenty-two
  and twenty-three. `--book`, `--limit`, `--glide-i`,
  `--glide-u`, `--join`, `--count-penalty`, `--division-penalty`, `--unsupported-long`,
  `--caesura-cost` and `--clusters` set the run and the prices.
- The nucleus table is built with `spike/mine_nuclei.py`, which counts every adjacent pair of vowel
  letters in the corpus outside the Aeneid and records how many tokens put the two inside one syllable
  against how many put a boundary between them, at each of the two positions that matter. It writes
  `artefacts/nuclei-corpus/nuclei.jsonl` and its manifest in one command, and the scanner reads it with
  `--nuclei`. Without the flag the join price is the flat one the orthography states, which is the
  price the earlier figures were measured at.
- The cluster table is built with `spike/mine_clusters.py`, which counts every run of consonants
  standing between two nuclei in the corpus outside the Aeneid and records, for each cut of the run, how
  many tokens put that many letters in the coda: `br` closes both letters in 411 of 2,633 tokens and
  `gn` in 87 of 11,066. It writes `artefacts/clusters-corpus/clusters.jsonl` and its manifest in one
  command, and the scanner reads it with `--clusters`. A coda of two or more consonants is then charged
  in proportion to the share of the run the corpus gives that cut, which is what prices `obr|` in
  `obruimur` and turns 2.411 into the line gold has.
- A doubled letter counts its two sounds in the syllable it sits in and the one it heads, and no
  further. `closing` keeps `x` and `z` at two for a coda, which is what weighs the syllable before an
  internal `x` heavy in 8,822 tokens of 8,851; `opening` counts every onset by the letters written
  there, so `a|xis` is light and `nemorōsa Zacynthos` is light on `sa`, 0 tokens of 12 weighing it
  heavy before a word-initial `z`. The division follows the mined shares (`x` at 0+1 in 8,940 of
  12,271, `z` at 0+1 in 149 of 149), so a single letter between vowels heads the syllable after it
  unless something pays for the coda.
- A word break goes the same way one step further: no combination of consonants at a word-initial
  position lengthens the syllable before it any further than a single stop would, so the run that
  opens the next word counts one at most (`weight_options(..., break_after=True)`). A single one still
  counts, because a coda consonant needs a consonant after it to stay in the coda and without it the
  consonant moves: `nōmen iit` is light on `men`, `-n b-` heavy. `pōnite spēs` (11.309) had no parse
  at all while `sp` counted two and now scans with gold's marks and pedecerto's; `Leucaspim` (6.334)
  is lost with it, where the lighter `ca` before `sp` leaves the scanner taking `eu` apart.
- `spike/mine_doubles.py` measures both the letters and the breaks and writes
  `artefacts/doubles-corpus/doubles.jsonl`, which nothing reads; its figures are in
  [`design/spike-report.md`](design/spike-report.md) §6. By the count of agreement the two rules are
  a wash: the letters fix 2.411, 3.270 and 8.14 and lose `gāza` (2.763), `omnīs exit` (5.492) and
  `āvēxēre` (2.179); the break cap fixes 11.309 and loses `Leucaspim` (6.334), and the pedecerto
  figure goes from 9,739 to 9,741.
- The gap report is `spike/mismatches.py`, which writes `artefacts/aeneid-gaps.txt`: the price table the
  run was charged at, a summary of the whole run, and then one aligned block per line showing the
  scanner, gold and pedecerto mark by mark. Each block names the kind of the first difference and the
  word it falls on, prints the two readings of that word, and prints the count the counts artefact and
  the names artefact hold for it. `--limit`, `--kind {both,gold,ped,neither}` and `--lines book.line,…`
  choose how many lines and which; `--meta`, `--counts` and `--names` override the artefacts the run
  recorded. Everything under `artefacts/` is gitignored, because a report quotes pedecerto line by
  line and its licence forbids publishing anything derived from it.
- The names artefact is produced by `spike/mine_names.py`, which runs both passes and writes both
  files in one command. The Latin pass takes the forms a mid-line capital proposes; the Greek pass
  takes the forms that look borrowed, which `counts.looks_greek` decides from a `y`, an opening `eu`,
  or one of the onsets `ch`, `th`, `ph`, `rh`, `mn`, `pt`, `ps`, whether or not their letters leave
  the count open. Merging the two by key, keeping the better-attested entry, gives 7,846 forms, and
  `lemmas.jsonl` beside them groups those forms under the lemma the lexicon gives, with the corpus's
  division kept as printed so that `v` and `u` stay apart: `Euander` divides `E|van|der` and `Eurus`
  divides `Eu|rus`, which is the whole of what a borrowed name's scansion has to say and the reason
  a class rule about Greek diphthongs was wrong. That is 3,712 lemmas over 116,042 tokens, and
  scanning the Aeneid against the artefact gives 9,777 lines agreeing with gold and 9,703 with
  pedecerto, against 9,755 and 9,680 for the counts artefact alone, so the names artefact adds
  twenty-two lines and twenty-three, measured 2026-12-02.

- Readings the rules cannot produce are kept as knowledge in
  `knowledge/syllabify/compressions.toml`, each with the count that supports it: `dehinc` scanned as
  one syllable is the first. A compression is offered only on a second pass, after every ordinary
  reading of the line has failed to fill the meter, and each line it rescues names the word and the
  licence in the scan record and in the gap report, so that the tricks stay countable and rare.

- The counts artefact is built with
  `autoscanner mine-scan-counts --artefact artefacts/gold --out artefacts/counts-aeneid --split training --exclude Vergil/Aeneid --minimum-tokens 1 --share 0.9 --limit 100000`,
  which takes sixteen seconds and keeps 34,527 forms covering 259,735 of the corpus's 268,761 hard
  tokens. Leaving the scanned work out of the mining is what makes the figure a measurement rather
  than a restatement. The floor is one token and the share is 90% because the artefact is evidence
  about the whole vocabulary rather than a list of curiosities, and because lowering it pays: on the
  Aeneid, a twenty-token floor at 95% agrees with gold on 96.65% of lines, five tokens at 90% on
  96.92, three on 97.06, two on 97.10 and one on 97.24, measured 2026-12-02. The limit is set high
  because the criteria already choose the forms, and the default of a thousand silently truncated the
  list.

- The M3 meters note lists five questions in §10 that are still unanswered: whether a stanza is matched
  as a unit, whether definitions ever take parameters, whether the event list is complete, whether `.`
  is emitted after every word, and whether a matcher may see anceps in its input.

- A fragment of a verse is reported by what its words are, not by what would fill a foot. The template
  has no position after the line's last syllable to check it against, so that syllable is left outside
  it rather than made heavy to complete a foot: `audierit!` is four syllables, `Swww`, and a reading
  that made `di` and `e` long would fill two spondees. Both placements are tried and the cheaper kept.
  Among the fragment parses themselves a break after an arsis is preferred to a break at a foot end,
  which is where gold's own fragments stop forty-eight times of fifty-eight. All 57 fragments under
  the rule agree with gold; before it, 45 of 55 did.
- A fragment is also compared with a whole verse that needed both of the licences saying it is a
  stretch: a spondaic fifth foot and a syllable count the corpus contradicts. Taking the cheaper of
  the two moves two lines, 2.787 and 6.835, and both move from disagreeing with gold to agreeing, with
  nothing lost to either oracle; a line taken this way carries the note that says so. The wider licence
  is worse: at a spondaic foot or a spent count it moves 38 lines and loses 9, at a spondaic foot alone
  it moves 33 and loses 4, and at a spent count alone it moves 7 and loses 5, so only the two together
  gain without loss.
- A vowel whose length no source states is short, and making it long is a decision that has to be paid
  for. Without the charge the choice costs nothing and the meter decides, which in a fragment means
  declaring every unknown vowel long to fill a foot: `Dardanidae` has four syllables and only `Dar` is
  settled, by position, so `SSSS` and `SwwS` tied at 10 and the template took the spondees. At a charge
  of four `SwwS` wins on price alone, and gold agreement goes from 9,783 to 9,813.
- Observations with evidence behind them that are not scheduled live in `docs/ideas/`, one note per
  idea, and `AGENTS.md` says what such a note carries. Six are open as of 2026-12-03: a false enclitic
  split on an unknown token ending in `-ne`, a lexicon entry whose lengths are counted per vowel letter
  so a division cannot spend one as a consonant, the two attested nuclei `ui` and `ue` that the
  classical profile does not list, the glide prices, which have never been put through the ladder that
  set the count price, the corpus's divisions stating vowel lengths in their macra, which
  `_recorded_cuts` throws away and which is what `mediāque` (4.76) turns on
  ([`ideas/division-lengths.md`](ideas/division-lengths.md)), and the fitted profile per work, which is
  the branch project to pick up once the gap reports have been read through.

