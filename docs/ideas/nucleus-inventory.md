# The classical profile lists five nuclei, and at least two attested ones are missing

**Observed:** 2026-12-02, from `knowledge/orthography/classical.toml` and the two corpus artefacts.

## The problem

`classical.toml` lists `ae`, `au`, `oe`, `eu` and `ei` as the pairs that stand as one nucleus. A pair
the profile does not list is admitted as a join at the default cost of one, which means the reader can
use it but pays for the privilege, and nothing records why it should be allowed. Two attested pairs
are in that position.

`ui` stands as one nucleus in `cui`: the counts artefact records `cui` as one syllable in 947 of 953
tokens, a share of 99.37%, with the division `cui`. The Greek profile lists `ui` at a join cost of one
with a source, and the classical profile does not list it at all.

`ue` stands as one nucleus in `tenue`: gold divides `tenueque` as `ten|ue|que` at Lucretius 6.1169, and
`artefacts/counts-aeneid/counts.jsonl` holds that form with three syllables and that division. No
profile lists `ue`.

The effect today is small, because an unlisted pair is still reachable at a price rather than being
excluded. It matters for the next step, which is to make an impossible nucleus unreachable: a rule
saying that a nucleus is one vowel or a pair the profile lists would, as the profiles now stand,
reject `cui` and `tenue`.

## Options

1. **List both pairs with the count behind each.** This keeps the rule simple and puts the evidence
   where the other quantities live. `ui` at zero and `ue` at one, with the sources quoted, says what
   the corpus does without pretending the two are equally common.
2. **List `ui` and leave `ue` at the default price.** The attestation for `ue` is a single word in a
   single poet, and a listed nucleus is a claim about the language rather than about one form.
3. **Leave both unlisted and express the rule as "one vowel, or a pair the profile lists, or a join
   under a price".** This avoids the claim but keeps the impossible chains reachable, so it does not
   achieve the phonotactic guarantee that a syllabifier wants.

## What would settle it

A count over the gold artefact of every pair that stands inside one gold syllable, against every
boundary that falls inside it, for each of the pairs the profiles do not list. That measurement is
the same shape as the one already recorded for the Greek diphthongs in `greek.toml`, and it would
give each candidate pair a share and a token count rather than an anecdote. It also needs to be done
per pair of letters, not per word, or `cui` will arrive as one data point.

## What done looks like

Every pair a reading can use as one nucleus is either listed with a measured source or is a single
vowel, and a syllable whose nucleus is neither is refused rather than priced. The count of syllables
that fail the test is zero on the Aeneid, and the number is printed beside the line agreement.