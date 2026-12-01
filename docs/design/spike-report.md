# Spike — where hexameter scanning loses its lines

**Status:** in progress, first measurement 2026-12-01. The harness is `spike/oracle_budget.py`; the
numbers below are from the 2,000 hexameter lines of Ovid's *Metamorphoses* and Vergil's *Aeneid* that
come first in the artefact's order and are in the headline sample.

## What was measured

Each line's weight sequence was built with progressively less oracle, and matched against the
hexameter definition of [`m3-meters.md`](m3-meters.md) (`Sww` or `SS` five times, then `S` and
anceps). Elided syllables are dropped in the gold row and, because nothing yet infers an elision, the
478 lines carrying one are excluded from the other two rows.

| weight sequence built from | lines legal | share |
|---|---|---|
| gold's own divisions, weights and elisions | 2,000 | 100.0000% |
| gold's divisions, the quantity code's weights | 100 | 6.5703% of 1,522 |
| the cheapest division and weighting the lattice offers | 95 | 6.2418% of 1,522 |

## What it says

The template is right: every line in the slice is legal when the analysis is handed gold's own
answer.

The word-level analysis, taken at its cheapest, produces a legal hexameter for one line in fifteen.
The cause is visible in a single word: `nova` is cheapest as `no|ua`, because M1's lattice admits the
`u` as a vowel and M2 then reads `ua` as a diphthong, which is heavy. Gold scans `no|wa`, two lights.
Nothing at the word level prefers one, and the meter is the only thing that can: `no|ua` makes the
line unmetrical and `no|wa` makes it scan.

So the error is not in the lexicon or the syllabifier taken alone; it is that the choice of division
and the choice of length are being made without the line. This is the claim M2's note §7 makes and
this measurement prices: a decoder that searches divisions and weights together is not an
optimisation, it is the thing that makes the analysis usable at all.

## What the harness had to work around

M2 states no weighting for a word's last syllable, because its weight depends on the first consonant of
the following word. The spike therefore stitches the line by hand: it takes each word's cheapest
syllables and recomputes the final one with the next word's onset. That is the boundary the decoder
inherits, and the interface between the lattice and the decoder has to make it explicit rather than
leave each consumer to rediscover it.

## Elision, and why it has three types

Elision is inferred, not read from gold, because gold's marks are one opinion and this project may
disagree with them. An elided syllable is still recorded, with the mark that removed it, so a
disagreement can be inspected rather than lost.

There are three kinds, and they are kept apart because they behave differently at a caesura:

| type | what happens | example |
|---|---|---|
| `standard` | a word-final vowel or `-m` merges with the next word's initial vowel or `h`, and the syllable is not counted | `multum ille` |
| `prodelision` | the vowel of `est` or `es` is lost after a preceding vowel, and the host keeps its own | `damnast` |
| `enclitic` | the vowel of `-que` is lost the same way, but the word break it stood at is *not* thereby removed | `arma virumque( )cano` |

The distinction matters because standard elision "kind of" removes the word break that a caesura
needs, and in Vergil an elided `-que` is claimed not to do so. That is an area where the received
account is thin, which is precisely why the type is recorded per syllable rather than a single
`elided` flag: whatever rule about caesurae is later adopted can then be tested against the parse
instead of being assumed.

## Defaults for the Aeneid tool, unless corrected

- **Partial lines** match a prefix of the hexameter definition and are reported as `partial`, with the
  feet they did fill. A partial line that is not dactylic at all is reported as `unscannable`, since
  the point is to distinguish a fragment from a failure.
- **Hypermetric lines** are allowed one syllable beyond the definition's longest and are reported as
  `hypermetric`, with the extra syllable named, rather than being run into the next line.
- **Output** is one JSONL record per line: the metronome string, the status, the elision events with
  their type and the word break each stood at, and the parse by foot.


## The two oracles for a scansion

**Hypotactic gold**, already in the artefact: each syllable carries `weight` (`long`, `short`,
`elided`, `unk`), a `resolution`, the `features` that license a weight, and the raw tokens behind
them. A scansion compares against that per syllable, aligned on the word, and a disagreement names
which of the two said what.

**Pedecerto**, `datasets/allpedecertoscans/VERG-aene.xml`, read as an independent second opinion. Its
Aeneid encodes one syllable per slot in a word: `<word sy="1A1b1c2A" wb="CM">Italiam</word>`, where
`1A`, `1b` and `1c` are the three positions of the first foot and `2A` the first position of the
second, with `T` marking a spondaic second position and `X` the line-final anceps, so a word's `sy`
string is its scansion position by position. The line carries `meter="H"` and `pattern="DDSS"`, and
each word carries a `wb` code for the word break it stands at, which is the caesura information.

The slot codes are settled. `A` is the arsis, always a longum in dactylic verse; `T` is the thesis, a
single longum which forms a spondee with the arsis; `b` and `c` are the two breves that follow an `A`
to form a dactyl; and `X` is the line-final anceps. A foot is therefore `Abc` (dactyl) or `AT`
(spondee), a line's last foot is `AX`, and a word's `sy` string reads as its scansion slot by slot.
The `wb` codes are the caesura, and there are three of them: `CF` is a weak caesura, a word break
after the first breve; `CM` is a strong caesura, a word break after the arsis; `DI` is a diaeresis, a
break after the thesis of a spondee or after the second breve of a dactyl. This project names them
weak, strong and diaeresis, and never by the gendered vocabulary the code letters stand for.

Aeneid 1.1 confirms the reading: `Arma` fills `1A1b` and carries `CF`, so its break falls after the
breve, and `Italiam` in 1.2 fills `1A1b1c2A` and carries `CM`, so its break falls after the arsis.

That makes the elided `-que` testable rather than merely claimed. A standard elision consumes the
word break it stood at, so the break cannot carry a caesura; an elided `-que` is claimed to leave the
break standing. Pedecerto records a `wb` code against the word, so its own judgement of the caesura
can be read off the file and compared with that claim, symbol by symbol, without adopting its
scansion as truth.

Its licence is CC BY-NC-ND 4.0, so it is an evaluation oracle only: nothing derived from it may be
published, which `docs/data.md` already records.


## Next

1. The Aeneid tool: hexameter assumed, divisions restricted to legal ones, elision inferred with its
   three types, and a status per line of `ok`, `partial`, `hypermetric` or `unscannable`.
2. The search itself: {division, weighting} per word against the template, with each word-final
   syllable resolved against the following onset.
3. The comparison of plan §7 — per-word analyses against a character-level automaton — once there is
   a scanner to compare.
