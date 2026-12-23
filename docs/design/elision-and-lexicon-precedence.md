# Position and lexicon precedence in the reader's prices

**Status:** draft for sign-off · **Date:** 2026-12-14

## 1. What it is for

Two defects surfaced by the hendecasyllable review, both in how the reader turns a lexicon reading
into a cost, and both general rather than line-specific.

The first is the order of elision and weight. At Catullus 14.12 the gold scan divides `ma|gnī` and
marks `ma` heavy, because the vowel before `gn` is long (Allen p. 71) and the two consonants also
make position. The reader's chosen reading elides `gnī` before `horribilem` and computes the
surviving `ma` without the `gn`, so it comes out light; the elision object already records `onset:
gn`, but the weight is settled before the onset is put back. The gold-matching parse therefore sits
at rank four and costs 13 instead of leading.

The second is the charge on a lexicon division. At Catullus 2b.3 the lexicon holds `soluit` with the
vocalic reading, lengths short-short-short, and the consonantal reading with an unknown middle
length. The reader nevertheless charges the vocalic division 46 against the consonantal reading's 5,
because the corpus counts take the `u` as a consonant 99 times in 100. A division the dictionary
states is treated as a guess against the corpus, which is the wrong authority: the lexicon is the
record of which word was written, and the counts are evidence about how a genuinely ambiguous
letter was taken. The correct reading is reachable only at rank seven.

## 2. Interface

No new public function. The changes are inside `spike/reader.py`, with the weight rule read from
`knowledge/quantity/position.toml` as it stands.

- The elision object keeps `onset`, `residual` and `break_at`. Its onset is the consonant material
  of the elided syllable that closes the syllable before it.
- A reading carries the source and tags its lexicon entry states. A reading is *stated* when its
  lengths are all known and it comes from a lexicon entry, and *guessed* when a length is `unk` or
  the form had no entry.

## 3. The rules

1. **Weight before elision.** When a word's final syllable elides, the syllable before the elision
   is weighted with the elision's onset consonants in its coda, before the elided nucleus is
   removed. Position and the lengthening classes are both read on those letters. An elision with no
   onset changes no weight. Prodelision keeps its direction: the host is weighted as it stands and
   the following word supplies the consonant.
2. **Lexicon precedence.** A stated reading pays no role or nucleus charge. The role and nucleus
   priors price only the choices a guessed reading leaves open: an `unk` length, a form with no
   entry, or a division neither the lexicon nor the knowledge base states. A stated reading keeps
   only the ordinary amounts: elision, final m, and whatever the shape prices.

## 4. Invariants

- The weight of a syllable that is not before an elision is untouched.
- The position table is not changed; only the letters it sees at an elision.
- A stated reading is never more expensive than the same reading was before the change.
- The prodelision and enclitic rules keep the direction they state.
- The change is countable in the baselines, and every line whose weight moves is reported.

## 5. Failure modes

A lexicographer's `unk` is not a statement of length, so the reading stays guessed. A reading whose
source is a correction rather than the lexicon is stated only if the correction states the lengths.
An elision whose onset is itself ambiguous, such as a final `-que` enclitic, is left to the rules
that already price the enclitic. Two elisions in a word fold the onsets in the order the divisions
give them.

## 6. Test plan

- 14.12 reads `magn` S and the gold-matching parse is the cheapest; a synthetic word ending in a
  short vowel before an elided `gn` syllable is heavy by both the lengthening table and position.
- 2b.3's `sol|u|it` is free and in the top three parses; a guessed reading with an `unk` length
  still pays the role price, on a synthetic form.
- The existing quantity tests and the elision tests pass unchanged; no syllable away from an
  elision moves.
- Rescan every baseline with one candidate at the default vector and report the agreement before
  and after: Aeneid 9,837, Satires 3,837, Epodes 341, Catullus 64 408, the Catullan hexameter set
  375 (driver 379), the elegiacs 639 (driver 646), and the hendecasyllables 536. The runs are the
  acceptance evidence, and a cost is reported as a line count, not smoothed.
