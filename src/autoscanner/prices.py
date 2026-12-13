"""Every amount the decoder charges, in one place, so that a profile can move them.

A price is not evidence and not code. It says how much a reading the meter would rather not see
costs, and two runs at different prices are two experiments, which is why a run records the table it
was charged at beside its records. The amounts live here rather than in the module that spends them
for one reason: a profile is a statement about a poet, and it can only be expressed if there is one
place the numbers come from and one name for each of them.

The values are the corpus-wide fit, arrived at by sweeping one price at a time against the Aeneid
unless a comment says otherwise. `docs/design/spike-report.md` §4 and §7 carry the ladders and the
reasoning; what is here is the number and the count that set it, because a price whose provenance is
not written down cannot be compared with another run's price. Every amount not marked as fitted is a
placeholder of the right order of magnitude.

Nothing here imports anything, so any module may read it.
"""

from __future__ import annotations

#: A letter that stands in two syllables at once, as `nn` in `annus`.
#:
#: A doubled letter closes the syllable it sits in and heads the next, which is worth something to a
#: reading that wants both a heavy syllable and a light one out of it.
GEMINATE_COST = 10

#: Two vowels side by side read as two syllables when the meter wants one.
EE_SPLIT_COST = 6

#: A spondaic fifth foot, which 23 of 9,833 Aeneid lines and 35 of 3,878 Juvenal lines use, measured
#: 2026-12-04. Fitted by ladder: it is the price that keeps the spondaic reading available without
#: letting it compete with a dactyl.
SPONDAIC_COST = 10

#: An elision, a hiatus, and a prodelision. Elision is expected, so it is cheap; hiatus is marked
#: because it is the reading a scribe would not have written; prodelision is free because where it
#: applies it is the reading the language takes.
ELISION_COST = 1
HIATUS_COST = 3
PRODELISION_COST = 0

#: A `u` or `i` read as a consonant. One that opens a word is free, because `uērus`, `uentus` and
#: `uia` are consonantal in the overwhelming majority; one inside the word costs two. Charging the
#: same for both positions cost 63 lines in one book.
GLIDE_ONSET_COST = 0
GLIDE_U_COST = 2
GLIDE_I_COST = 2

#: Joining two vowels into one nucleus, when the pair has no table of its own to price it.
JOIN_COST = 1

#: A reading whose syllable count the corpus contradicts, charged per syllable of difference.
#:
#: The ladder is the argument: gold agreement is 9,738 lines at ten, 9,812 at twenty and 9,813 at
#: forty and at eighty, measured 2026-12-02, so the price saturates at forty. Twenty was the figure
#: while the count was the only evidence the decoder read.
COUNT_PENALTY = 40

#: A syllable boundary drawn where the corpus draws it elsewhere, charged per boundary.
#:
#: Gold agreement is 9,769 lines with the charge off, 9,777 at four and at ten, 9,778 at twenty and
#: at forty; pedecerto gives 9,694, 9,703, 9,703, 9,702 and 9,702 over the same runs. Four is the
#: last price at which both oracles improve together.
DIVISION_PENALTY = 4

#: Making a vowel long whose length no source states, charged per syllable.
#:
#: Silence is not evidence for length. Gold agreement is 9,783 lines with the charge off, 9,810 at
#: two, 9,813 at four, 9,812 at six and 9,812 at eight, measured 2026-12-02.
UNSUPPORTED_LONG_COST = 4

#: A fragment that stops at a foot end rather than inside one.
#:
#: Of the fifty-eight fragments in the Aeneid, gold ends one syllable into a foot forty-eight times
#: and at a foot end eight times. Four is where the charge stops changing anything.
CAESURA_COST = 4

#: A reading the rules cannot produce, offered only after every ordinary reading of the line failed.
COMPRESSION_COST = 40

#: A vowel the evidence never spoke about, and the silence charged once per word rather than per
#: syllable. Refunding the per-syllable charge leaves the divisions to compete on their own merits.
UNKNOWN_VOWEL_COST = 4
SILENT_WORD_COST = 8

#: The ceiling a joined pair of vowels is charged against, in proportion to the share of the corpus
#: that divides the pair: nothing for `ae`, the whole of this for a pair never joined.
NUCLEUS_MAX_COST = 20

#: What a printed macron adds to the price of joining a pair of vowels.
#:
#: A long vowel does not begin a diphthong, and the corpus uses the macron to say so: `āera` is
#: three syllables 158 times and `aera` two syllables 89 times, and a long first element stands
#: inside one syllable 8 times in 85,488 among the true diphthong pairs, measured 2026-12-11. A
#: price rather than a prohibition, because those 8 exist, and the mark on the second element
#: counts too: `aēnōs` and `Grȳnēus` are split by the same rule.
#:
#: The ladder, measured 2026-12-11 over the Aeneid with the text stripped of its macra and the mark
#: taken from the lexicon instead: nothing at 0 gives 9,792 lines agreeing with gold, eight gives
#: 9,797, twelve 9,798, twenty 9,797, and forty collapses to 9,781 as the price starts splitting
#: pairs the poet joined. The Epodes do not move at any value, so twelve is fitted on the Aeneid
#: alone, and the eight lines it wins there are `aera`, `aeris` and `aenos`, where a dictionary
#: marks the vowel the printed text no longer can. Re-measured against the current lock,
#: 2026-12-13: 9,793 at nothing and 9,799 at twelve, so the surcharge is worth six lines; Seneca's
#: `ia6g` loses two without it and the Epodes do not move.
MACRON_JOIN_COST = 12

#: A coda of two or more consonants the corpus does not close, in proportion to the share of the
#: corpus that closes it. The ceiling is here rather than in the syllabifier because it is an
#: amount a profile may move.
CLUSTER_MAX_COST = 20

#: A pentameter whose second half closes with a spondee rather than a dactyl.
#:
#: 8 of 18,560 gold pentameters do it, measured 2026-12-04, so the shape is legal and disfavoured.
#: Provisional: the price has not been through a ladder.
LOOSE_CLOSE_COST = 20

#: A hexameter whose third foot carries no strong caesura, or a weak one where the corpus prefers a
#: strong. Provisional, and not yet charged by anything.
THIRD_FOOT_CAESURA = 8
