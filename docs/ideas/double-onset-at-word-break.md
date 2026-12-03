# A `z` that opens a word is not the two consonants Allen makes it

**Observed:** 2026-12-03, from `spike/mine_doubles.py` and the table it writes to
`artefacts/doubles-corpus/doubles.jsonl`.

## The problem

`knowledge/syllabify/latin.toml` lists `z` in `[[double]]`, on Allen's statement (*Vox Latina*, 2nd
edn, 2004, p. 45) that it stands for `dz` and so counts as two consonants. `closing` therefore counts
a `z` twice wherever it falls, which settles quantity in two places: inside a word, where the `z` must
close the syllable before it, and at a break, where a word-final short vowel stands before a `z` that
opens the next word and is made heavy by it. `nemorōsa Zacynthos` (3.270) is the case that raised the
question: the corpus and pedecerto both leave the `a` of `nemorōsa` light, and the scanner makes it
heavy, so the line has no legal placement and the fragment path discards `thos` to fit it.

## The evidence

Mined from the corpus outside Vergil/Aeneid, every word and every break it weights:

| the letter | puts it in the coda | puts it at the head of the next syllable |
|---|---|---|
| `z` inside a word | 0 | 123 (0.00% closes) |
| `x` inside a word | 10,473 | 8,851 (54.20% closes) |

| the onset | the break is heavy | light |
|---|---|---|
| `z` | 53 (70.67%) | 22 |
| `x` | 7 (100.00%) | 0 |
| `st` | 72 (100.00%) | 0 |
| `sc` | 32 (100.00%) | 0 |
| `sp` | 69 (98.57%) | 1 |
| a single consonant (`b` 34.01%, `d` 35.53%, `s` 37.75%, `t` 39.05%, `c` 41.08%) | about a third | about two thirds |

The aggregate is the wrong cut, because a long final vowel is heavy whatever follows it. Read by the
length the lexicon gives that vowel:

| the onset | the final vowel | the break is heavy | light |
|---|---|---|---|
| `z` | short | 8 (44.44%) | 10 |
| `z` | long | 15 (100.00%) | 0 |
| `z` | mixed | 27 (69.23%) | 12 |
| `x` | short | 1 (100.00%) | 0 |
| `st` | short | 137 (91.95%) | 12 |
| `sp` | short | 158 (88.27%) | 21 |

So the corpus's own divisions never make a `z` close a syllable inside a word — 123 to nothing, and 26
to nothing in the Aeneid — which says the letter is a single onset consonant for division, unlike `x`,
which closes slightly more often than it heads. And before a `z` that opens the next word the syllable
is heavy only 8 times in 18 where the final vowel is short, against 137 in 149 before `st`: a `z` at a
break behaves like nothing so much as an ordinary single consonant, whose heavies are the long vowels
the aggregate hides.

## Options

1. **Take `z` out of `[[double]]` altogether.** Then it divides as a single consonant, `ga|za` and
   `Za|cyn|thos`, and at a break it closes nothing: the light reading is free and the heavy one is not
   offered. This is what 123 to nothing says, and it is what would let 3.270 scan whole.
2. **Keep the double only inside a word and price the break.** The two places are separately
   measured and need not be decided together: inside, the letter closes 0 times; at a break, it is
   heavy 8 times of 18, which is a real minority reading and could be kept at a cost.
3. **Price the letter by its shares, as the nuclei and clusters tables now do.** A `close` or `heads`
   share for each doubled letter, and for each letter as an onset at a break, charged in proportion
   rather than by the flat `[[double]]` statement. This is the same shape as the other two tables and
   would need no new kind of rule, only a new table.
4. **Do nothing, and read 3.270 as gold's licence.** The corpus disagrees with both oracles nowhere
   else in an informative population, so the cost of doing nothing is one line and one rule that the
   corpus's 123 tokens contradict.

## What would settle it

An ADR stating whether `[[double]]` is a claim about spelling or about quantity: if it is about
spelling, `z` belongs there and the break needs its own price; if it is about quantity, the corpus's
divisions settle `z` against it and the table entry goes. The measurement above is the whole of the
evidence either way, and the ladder that set the other prices is not needed, because the question is
which reading the corpus uses rather than where a price should sit.

## What done would look like

`closing` counts `z` once, the divisions the corpus gives `gaza` and `Zacynthos` are reachable without
a price, the eight word-final differences are unchanged or fewer, and 3.270 scans whole at fifteen
syllables with the same marks as gold and pedecerto.
