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

**The experiments so far** are in [`design/spike-report.md`](design/spike-report.md) and
`spike/oracle_budget.py`. On 2,000 hexameter lines of Ovid's *Metamorphoses* and Vergil's *Aeneid*,
gold's own answer is legal 100% of the time; gold's divisions with derived weights gives 6.57% of the
1,522 lines without elision; the cheapest lattice division gives 6.24%. The cause is one word: `nova`
is cheapest as `no|ua`, because M1 admits the `u` as a vowel and M2 then reads `ua` as a diphthong,
whereas gold scans `no|wa`. Nothing at the word level prefers the right reading and only the line can,
which is M2's claim that division and weight must be chosen together, now priced.

## What to build next

A tool that scans the Aeneid, assuming hexameter, accepting only legal divisions, with these decisions
already taken by the project lead:

1. **Elision is inferred, not read from gold**, because we may disagree with gold. Three types, kept
   apart per syllable: `standard` (a word-final vowel or `-m` merges with the next word's onset), the
   `prodelision` of `est`/`es`, and the elision of the enclitic `-que`, which is separate because in
   Vergil it is claimed not to remove the word break a caesura needs while a standard elision does.
2. **Four statuses per line**: `ok`, `partial`, `hypermetric`, `unscannable`. A partial line matches a
   prefix of the definition and reports the feet it filled; a fragment that is not dactylic at all is
   `unscannable`, so the two are never conflated. A hypermetric line gets one syllable beyond the
   definition's longest and is flagged, not run into the next line.
3. **Output is one JSONL record per line**: the metronome string, the status, the elision events with
   their type and the word break each stood at, and the parse by foot — plus the syllable-and-weight
   scansion per line, compared with both oracles below.
4. **Two oracles.** Hypotactic gold, per syllable, from the artefact. Pedecerto,
   `datasets/allpedecertoscans/VERG-aene.xml`, as an independent second opinion: `sy="1A1b1c2A"` reads
   as scansion slots (`A` arsis, a longum; `T` thesis, a single longum forming a spondee; `b`, `c` the
   breves of a dactyl; `X` the line-final anceps), and `wb` names the caesura: `CF` weak, a break after
   the first breve; `CM` strong, a break after the arsis; `DI` diaeresis, after a spondee's thesis or a
   dactyl's second breve. Pedecerto is CC BY-NC-ND 4.0: an evaluation oracle only, nothing derived from
   it published.

## Traps this session found

- **The cheapest division is not the scanning division.** A word-level analysis chosen without the line
  scans a hexameter one time in fifteen (see the numbers above).
- **M2 weights no word-final syllable**, because its weight depends on the next word's onset. The spike
  stitches that by hand; the interface between lattice and decoder has to make it explicit.
- **A division carries its resolution** (`Division.roles`), because a glide and a diphthong share the
  same cuts and the lattice keeps only the cheaper reading.
- **`nova` is `no|ua` at cost 0** and `no|wa` is what a hexameter needs. Keep the word as a fixture.
- **`v` and `j` occupy normalised vowel slots with no evidence in them** (ADR 0008), so a reading always
  aligns with its key.
- **The `wb` letters are the gendered vocabulary** the project refuses: `F` is the break after the breve
  and `M` the break after the longum, which is the opposite of what the names suggest.

## Working notes

- Four gates before any commit, on either branch: `ruff check .`, `mypy`, `pydoclint src`, `pytest`.
- The artefacts used by the spike live in `/tmp` and do not survive. Rebuild them with:
  `autoscanner build-gold --source ~/code/syntax-danger-paper/hypotactic_data_6_17_2025 --out /tmp/autoscan-gold2`
  and `autoscanner build-lexicon --index ~/.local/share/wikt/index.sqlite --lewis-short datasets/perseus-ls/lat.ls.perseus-eng1.xml --out /tmp/autoscan-lexicon-full`
  (about a minute, 1,095,088 keys, sha256 `a5c0b109…`). The morphology artefact is only needed for the
  M2 gate, not for scanning.
- The M3 meters note lists five questions in §10 that are still unanswered: whether a stanza is matched
  as a unit, whether definitions ever take parameters, whether the event list is complete, whether `.`
  is emitted after every word, and whether a matcher may see anceps in its input. They can wait until
  the experiments say which of them matter.
