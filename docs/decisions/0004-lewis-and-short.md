# 0004 — Lewis & Short is the lexical source for vowel quantity

**Status:** accepted · **Date:** 2026-11-30 · **Decided by:** project lead · **The ranking is superseded by ADR 0005; everything else here stands**

## Context

M2 needs vowel length for the words the corpus uses. The Wiktionary index covers 75,001 of the
99,330 corpus keys and leaves 24,329 silent; among the vowels it does speak for, 15.6% are divided
between readings and 7,083 of the held-out determinable vowels are simply wrong.

The Oxford Latin Dictionary would be the better authority on hidden quantity, but it cannot be read:
the copy in hand has no text layer, and every OCR tried — macOS Vision, CATMuS Print, the two CLLG
models, PP-OCRv6, and the ABBYY layer on archive.org — returns **zero** macra, because the marks are
not in those engines' character sets.

The Perseus encoding of Lewis & Short (*A Latin Dictionary*, 1879) carries its headwords with both
macra and breves: `<orth>būcĭna</orth>`, `ăbȳdos`, `ăchaemĕnĭus`. It holds 51,596 entries, 71,910
headwords of which 58,027 carry a mark, and it is the same file Logeion parses, storing the marked
form beside the stripped lemma for lookup.

## Options considered

1. **Recover the OLD by image analysis.** Rejected for now. It needs a bespoke macron classifier
   validated against pages read by eye, which is a project rather than a step, and it buys accuracy
   rather than unblocking anything.
2. **Wiktionary alone.** Rejected as the only lexical source. It is silent on names and compounds —
   exactly the population the corpus's silent words belong to — and it cannot settle a disagreement
   with itself.
3. **Lewis & Short from Perseus, ranked above Wiktionary.** Accepted.

## Ruling

Lewis & Short is a source of vowel length for M2, and it ranks above Wiktionary where both speak.

Its marks are read as follows: a macron is a long vowel, a breve a short one, and an unmarked vowel
is **unknown**, because L&S does not mark every short vowel and silence there is not evidence of
length. This is the same discipline as ADR 0003: a mark states a length, and the absence of a mark
states nothing.

The XML is downloaded locally, gitignored and never committed. Readings derived from it name the
headword as their evidence.

## Consequences

- The lexicon builder gains a second parser, and `Reading` gains a source so that cost can rank L&S
  above Wiktionary when the two disagree.
- The headword is a lemma, so the source fills 1,593 of the 24,329 silent types directly — the names
  and compounds — and the rest of its value arrives through morphology, which projects a lemma's
  lengths onto its inflected forms.
- Licences are compatible: the text is public domain and the Perseus encoding is CC-BY-SA, the same
  share-alike that artefacts derived from the hypotactic corpus already carry.
- The OLD is left out of the plan. Nothing in the repository depends on it, and the question of
  reading its marks by machine can be reopened if a validated classifier ever exists.
