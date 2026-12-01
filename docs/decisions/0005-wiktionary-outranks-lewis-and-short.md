# 0005 — Wiktionary outranks Lewis & Short; the dictionary fills gaps

**Status:** accepted · **Date:** 2026-11-30 · **Decided by:** project lead · **Supersedes:** the
ranking in ADR 0004

## Context

ADR 0004 put Lewis & Short above Wiktionary on the argument that an edited dictionary which marks
short vowels as well as long ones must know better than a wiki. That argument was testable and has
been tested, on the held-out works and on the 126,621 vowels gold determines there and which are not
diphthongs:

| lexicon | accuracy | divided | silent |
|---|---|---|---|
| Wiktionary alone | 97.6804% | 16.1981% | 24,504 |
| Lewis & Short as a gap-filler | 96.9293% | 16.0140% | 23,324 |
| Lewis & Short first | 96.2958% | 12.8929% | 23,324 |

Where both dictionaries speak they do not disagree: an audit of ten cases found no definite
contradiction between them, and the disagreements that did appear were artefacts of our own parsing —
homographs counted as division, enclitic and abbreviation headwords normalised onto ordinary keys,
diphthongs scored as if a lexicon should state them. All three are fixed.

What remains is a trade. Lewis & Short adds 1,180 spoken vowels and settles 3.3 points of ambiguity,
and its extra answers are right about 69% of the time as a gap-filler and 61% as the ranking source.
The reason is visible in the entries: its headwords are lemmas, so the vowels it alone can answer for
belong mostly to names and compounds, where a dictionary's quantity and a poet's practice part company
more often.

## Options considered

1. **Lewis & Short first**, as ADR 0004 ruled. Best ambiguity, worst accuracy — it overrides a form
   index with a lemma dictionary.
2. **Wiktionary first, Lewis & Short as a gap-filler.** Accepted.
3. **Wiktionary alone.** Best accuracy, but throws away 1,180 vowels and a third of the possible
   ambiguity reduction.

## Ruling

Wiktionary is the ranking source for vowel length. Lewis & Short supplies a reading only where
Wiktionary is silent. Everything else in ADR 0004 stands unchanged: a macron is long, a breve short,
an unmarked vowel unknown; the file is downloaded locally, gitignored, and its derived readings name
the headword.

## Consequences

- The rank in `quantity.rank_of` is Wiktionary 0, Lewis & Short 1, and cost follows rank.
- The M2 gate records the middle row: 96.9293% accuracy, 16.0140% divided, 23,324 silent on the
  held-out works.
- The question is expected to reopen at M3, where the meter arbitrates line by line instead of a
  corpus metric arbitrating vowel by vowel.
