# A lexicon entry states one length per vowel letter, and a division may spend them differently

**Observed:** 2026-12-02, from `spike/hexameter.py`, `src/autoscanner/quantity.py` and the run in
`artefacts/aeneid-scan.jsonl`.

## The problem

`_reading_lengths` accepts a reading only when it states one length per vowel letter of the word, and
`structure` then hands each syllable the length belonging to the first letter of its nucleus. Both
count vowel letters the same way, so the two agree with each other and disagree with any division that
decides a vowel letter is a consonant.

`puluis` is the case that showed it. The lexicon's entry states three lengths, for `u`, for the letter
that normalisation folded out of the printed `v`, and for `i`. A division that puts that second letter
in an onset — `pul|vis` — has two vowels and therefore cannot use the entry at all; it falls back to
the class rules and pays for silence. The divisions that keep the letter as a vowel can use the entry,
so the cheaper reading is the wrong one, and `pu|luis` is what the scanner produced until the artefact's
recorded division was priced. The price fixed the symptom: the recorded division is now evidence that
the boundary falls after `pul`, which is worth four. The misalignment underneath is still there.

It is not confined to `v`. The same arithmetic applies to a printed `j`, and to any case where a
division decides differently from the letter count: an enclitic split forced the same question and was
answered with a mask of positions rather than by repairing the count.

## Options

1. **Key the lengths by letter position.** A reading would state a length against each vowel letter's
   index, and `structure` would look up the nucleus's first position instead of a running ordinal. A
   division that spends a letter as a consonant simply never asks for its length, so the entry becomes
   usable by every division, and the join and glide prices decide the division rather than the
   alignment. This is the general repair and it subsumes the enclitic mask.
2. **Let a reading declare which of its slots may be skipped.** A smaller change: the evidence carries
   a set of optional slots, and `_reading_lengths` tolerates a division that skips exactly those. It is
   the same idea with less of the interface changing, and it keeps a second concept where one would do.
3. **Leave it and rely on the recorded division.** Cheapest, and it is what the code does today. It
   fails for every form the counts artefact does not hold, which is 61 of the 89 lines that still
   disagree with gold, and it cannot help a word that is scanned for the first time.

## What would settle it

The measurement that settles it is already cheap: the number of Aeneid tokens whose division differs
from the recorded division is 18 with the price in place, and the same number with the alignment
repaired and the price set to zero would say whether the alignment alone is enough. If it is, the
price becomes a redundancy rather than a crutch, and could be removed or kept as a tie-breaker.

## What done looks like

A word's evidence is indexed by letter, not by vowel ordinal, and a division is free to decide that any
vowel letter is a consonant. The recorded division then earns its place as evidence about boundaries
rather than as the only thing standing between the decoder and the wrong reading, and a form the
artefacts do not hold divides the way the language does rather than the way the count of letters
allows.