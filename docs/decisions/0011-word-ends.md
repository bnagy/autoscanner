# 0011 — What a word is, and where a word end falls

**Status:** accepted · **Date:** 2026-12-08 · **Decided by:** project lead

## Context

Two questions are easy to confuse and have different answers.

The first is what a **word** is, for the purposes of looking a form up and counting its syllables.
`liminaque` is the host `limina` plus the clitic `-que`, and the corpus labels it as one word of
four syllables. The scanner has to know both parts, because the lexicon and the counts artefact hold
the host, while the syllable count, the word's identity in the record and the pentameter's disyllabic
ending are all of the token.

The second is where a **word end** falls in the verse, because that is what a meter's statements
about breaks are tested against: the pentameter's hemistich joint, the third-foot caesura, and any
diaeresis. Here enclitics make no difference at all: no scansion places a break between a host and
its clitic, so the token's end is the break, and the corpus never offers the alternative. Two things
do move a break, and both involve the boundary between two printed words. Prodelision fuses `factum
est` into `factumst`, so the break stands after the `st` and not between the words. A standard
elision takes the last syllable of a word away, and the question is whether the break that syllable
stood at survives the loss.

The claim the meters note makes about the third case is narrower than a rule: an elided `-que` is
said to leave its break standing, where an ordinary elided syllable does not, because the `/kw/`
moves forward into the next syllable and the ear still hears a word end. That is a claim about
Vergil's practice and it is measurable, so it is recorded as a question and not as a setting.

## Options considered

1. **Treat each printed word as a word end.** Rejected. `factum est` would then offer two breaks,
   which is more than the verse has, and a meter that counted the wrong one would be satisfied by
   accident.
2. **Give a profile a switch for whether enclitics end a word.** Rejected as a confusion of the two
   questions: there is no evidence for a break inside a token and none against it, because no scansion
   ever places one there.
3. **Separate word identity from word ends, and make the elided `-que` a measurement.** Accepted.

## Ruling

A token is read as a **host plus clitic** where it has one: the host supplies the form the lexicon and
the counts artefact are asked about, and the token supplies the syllable count and the word the meter
sees. An enclitic does not create or move a word end.

A **profile** states two standing decisions about word ends, each a closed choice and neither about
enclitics: whether prodelision fuses the auxiliary onto its host (`part-of-host`) or keeps the two
printed words apart (`own-word`), and whether an elision removes the break it stood at
(`removes-break`) or leaves it standing (`keeps-break`). The defaults are `part-of-host` and
`removes-break`, and a report states which a run used.

Whether an elided `-que` leaves its break standing is not a setting. The record of a line states the
break each elision stood at, so the claim can be settled against pedecerto's `wb` codes, and until it
is settled the scanner keeps a standard elision and an enclitic one apart in the record.

## Consequences

- The record carries the break position of every elision, which costs a single field and makes both
  the `-que` question and the general elision-versus-break question answerable from a scan rather than
  from a new run.
- Counting the clitic with its host changes the pentameter's final-word measurement by a wide margin:
  of 234 apparent monosyllabic endings in Ovid, 232 are a form of `esse` leaning on the word before.
- A profile can move a break without touching the lattice, because the decision is about where a
  boundary stands and not about how a word divides.
- If pedecerto shows that an elided `-que` keeps its break and an ordinary elision does not, the
  `keeps-break` value becomes conditional on the clitic and this ruling is amended; the measurement
  comes first.
