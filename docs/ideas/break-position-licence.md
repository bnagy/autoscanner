# A word-initial `st`, `sp` or `sc` closes the syllable before it only about two fifths of the time

**Observed:** 2026-12-03, from `spike/mine_doubles.py` and the table it writes to
`artefacts/doubles-corpus/doubles.jsonl`.

## The problem

Our engine settles a word's last syllable against the head of the next word and, where that head is
two consonants, offers the heavy reading alone: `-a` before `spēs` is heavy and there is no light
reading to choose. The corpus does not behave that way. `pōnite spēs` (11.309) is light on `te`, and
the scanner disagrees with both oracles on that line and on nothing else of its kind, because there
it takes the only reading it has and the reading is the minority one.

## The evidence

Every word-final open syllable in the corpus with one short vowel and no diphthong, taken against the
onset of the next word — the population where a heavy can only come from position, since the vowel is
short and nothing closes it:

| the onset of the next word | the syllable is heavy | light | heavy share |
|---|---|---|---|
| `sc` | 18 | 25 | 41.9% |
| `st` | 10 | 15 | 40.0% |
| `sp` | 9 | 17 | 34.6% |
| a stop plus a liquid (`pr`, `tr`, `cr`, `cl`, `fl` …) | 12 | about 5,000 | 0.2% |
| a single consonant | 135 | 58,017 | 0.2% |

Inside the Aeneid the same test has one instance of an s+stop head, `pōnite spēs` (11.309), and it is
light; the 301 stop-plus-liquid heads there are light in every one.

So the corpus's practice has three degrees where our engine has two: a single consonant never makes
position, a stop plus a liquid is optionally heavy but almost never is (0.2%), and `st`, `sp` and `sc`
are genuinely optional at about two fifths. Our engine gives 0 to the first, a priced licence to the
second — `muta_cum_liquida` already works this way — and the whole of it to the third.

## Options

1. **Leave it.** The class is one Aeneid line and the evidence for the licence is 37 tokens in the
   corpus and 1 in the Aeneid. Nothing else moves, and the price of being wrong is small and already
   counted.
2. **Price it as a licence, the way a stop plus a liquid is priced.** In `weight_options` the branch
   that now returns heavy alone would return the light reading at cost 1 and the heavy at cost 0, or
   the reverse, and the split of 10 to 15 would set the price as the nuclei and clusters tables set
   theirs. This needs no new table, only the share recorded beside the branch it explains.
3. **Give the onset class its own table**, as `artefacts/clusters-corpus` and
   `artefacts/doubles-corpus` now have, keyed by the head of the next word and the length of the
   vowel before it, and charge each head in proportion to the share of the corpus that makes it
   heavy. This is the general form of the second option and would also carry the stop-plus-liquid
   licence, which is now a flat judgement rather than a measurement.

## What would settle it

A sweep of the licence price at one, two and four over the whole Aeneid, comparing gold and pedecerto
agreement against the run with no licence. The question is not what Latin does — the corpus answers
that — but whether the Aeneid has enough instances to show the gain, and whether a light reading before
`st` ever costs a line elsewhere. If the sweep moves no line beyond 11.309, the licence is a
description of the corpus rather than a change to the scanner, and it belongs in the note beside
`muta_cum_liquida` where it can be read.

## What done would look like

A word-final short syllable before a word-initial s+stop is free when light and charged when heavy, or
the reverse, at a price taken from the 37 tokens above; 11.309 scans with gold's marks and pedecerto's;
and no other line of the Aeneid moves.
