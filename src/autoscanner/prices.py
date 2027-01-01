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

#: A spondaic fifth foot, which 23 of 9,833 Aeneid lines and 35 of 3,878 Juvenal lines use, measured
#: 2026-12-04. Fitted by ladder: it is the price that keeps the spondaic reading available without
#: letting it compete with a dactyl.
SPONDAIC_COST = 10

#: The three realisations of the aeolic base, `SS`, `Sw` and `wS`. The default vector leaves all
#: three free; a profile prices the ones its author avoids. In Horace's Odes, 805 of 806
#: aeolic-base lines are `SS` in gold, measured 2026-12-28; `knowledge/profile/horace.toml` prices
#: the two light readings while leaving `SS` free.
AEOLIC_SS_COST = 0
AEOLIC_SW_COST = 0
AEOLIC_WS_COST = 0

#: The light reading of position four in the Sapphic hendecasyllable. Gold has S there in all 615
#: Sapphic Odes lines in Horace, while Catullus 11 and 51 have three light fourths in thirty,
#: measured 2026-12-30; the default leaves it free and `horace.toml` prices it, measured against the
#: Odes scan.
SAPPHIC_LIGHT_FOURTH_COST = 0

#: The hendecasyllable's first choriamb replaced by a molossus, `S w w S` -> `S S S`. Catullus uses
#: it in fourteen of the 552 hendecasyllables, measured 2026-12-13, and it is rare enough to price:
#: at four the full eleven-position reading wins 2b.3, where the contracted reading would otherwise
#: be one point cheaper, while the fourteen molossus lines, which have no full alternative, still
#: scan.
MOLOSSUS_COST = 4

#: An elision and a hiatus. Elision is expected, so it is cheap; hiatus is marked because it is the
#: reading a scribe would not have written. Prodelision is not priced: where it applies it is the
#: reading the language takes. Measured 2026-12-14 against the Aeneid with the third-foot caesura
#: charge: at six 10.136 is lost; at eight the six caesura-linked lines all agree with gold and
#: 4.266 is fixed, giving `line ~ gold` 9,847 and 47 gold gaps with no new gap.
ELISION_COST = 1
HIATUS_COST = 8

#: A `u` or `i` read as a consonant where the nuclei table does not price the choice. All three
#: fallback positions are charged one; the corpus's nuclei table supplies the price wherever it
#: has a record, and measured 2026-12-20 these fallbacks reach no line of the eleven works.
CONSONANTAL_ONSET_COST = 1
CONSONANTAL_U_COST = 1
CONSONANTAL_I_COST = 1

#: Joining two vowels into one nucleus when the nuclei table has no record for the pair.
JOIN_COST = 1

#: A licensed coalescence of a preverb's vowel with the vowel that begins the stem, one heavy
#: syllable where the letters otherwise stay apart, as `praeoptarit` heads with `praeop`. The
#: licence list is what keeps the reading out of poetry that does not take it; the price is the
#: general dial for synizesis, and the two `h` variants below have amounts of their own.
SYNIZESIS_COST = 40

#: The `VhV` form: two identical vowels with an intervocalic `h`, scanned as one heavy position.
#: It is early and informal: at four the Aeneid takes it on lines gold does not and loses eight
#: lines, measured 2026-12-14, so the corpus-wide vector prices it out at 1000 and
#: `knowledge/profile/catullus.toml` lowers it to five.
VHV_SYNIZESIS_COST = 1000

#: The variant with two different vowels across an intervocalic `h`, as `dehinc` scans one syllable
#: in the corpus 27 times against 22 two-syllable tokens, measured 2026-12-01. The licence is
#: semi-normal rather than a one-word exception, so it is offered beside the uncontracted reading
#: and priced per profile. The corpus-wide vector starts at four; an author profile may lower it
#: where the practice is freer, as the early poets are expected to be.
NONIDENTICAL_H_SYNIZESIS_COST = 4

#: An ionic a minore foot (wwSS) retained without the galliambic's usual anaclasis, as an
#: alternative to either of the two opening feet. The default vector prices it out of use;
#: Catullus' profile lowers it to sixteen for 63.54, which Ellis's account scans with both opening
#: feet un-anaclastic, measured 2026-12-20.
IONIC_MINORE_COST = 1000

#: The syncopated galliambic clausula, which omits the final `w S` after the third pair. Catullus
#: uses it at 63.78, the one line of the 93 whose gold weights fit the shortened eleven-component
#: shape, measured 2026-12-20. The corpus-wide vector prices it out of use and an author profile
#: lowers it where the shortened form is licensed.
SYNCOPATED_COST = 1000

#: A syllable whose coda and next onset make position, when one of the consonants that count is a
#: continuant, may be read light at this charge. 0 means the licence is not offered; a poet's
#: profile sets the amount where his practice licenses the reading, as Catullus' does at 116.8.
SOFT_POSITION_COST = 0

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

#: A fragment that stops at a foot end rather than inside one, or a strong second- or fourth-foot
#: caesura lost to a non-enclitic elision when no strong third-foot caesura survives.
#:
#: Of the fifty-eight fragments in the Aeneid, gold ends one syllable into a foot forty-eight times
#: and at a foot end eight times. Four is where the charge stops changing anything.
CAESURA_COST = 4

#: A reading the rules cannot produce, offered only after every ordinary reading of the line failed.
COMPRESSION_COST = 1

#: A syllable handed to the next verse. Only a syllable that could elide may be, so the licence is
#: always for an open syllable or one closing in `m`; the ordinary case is the enclitic `-que` at a
#: line end, and any other syllable is a claim the corpus rarely makes there, so it costs more.
#: Both are charged once per line, not once per metre.
HYPERMETRIC_COST = 1
HYPERMETRIC_OTHER_COST = 30

#: The charge for taking a fragment instead of a whole verse whose chosen readings contain a
#: completely unsupported internal weight. Measured 2026-12-22 across the 16 current scans: at 19
#: the unsupported-weight trigger fixes Catullus 95b.1 and Aeneid 9.721 with no agreement loss; at
#: 18 an Epodes line also switches and loses agreement, and at 19.5 95b.1 no longer switches.
FRAGMENT_COST = 19

#: The refund the reader takes back per unknown syllable, twice: once for the length evidence and
#: once for the unknown-vowel weight. `quantity.py` still charges its own `UNKNOWN_COST` of four,
#: so at this value three a word with an unknown vowel pays the flat `SILENT_WORD_COST` plus two
#: per unknown syllable; at four the per-syllable charge cancels exactly. Three gained five lines
#: over four on the Aeneid and Satires, measured 2026-12-20.
UNKNOWN_VOWEL_COST = 3
SILENT_WORD_COST = 8

#: The ceiling a joined pair of vowels is charged against, in proportion to the share of the corpus
#: that divides the pair: nothing for `ae`, the whole of this for a pair never joined.
#:
#: Measured 2026-12-11 over the Aeneid: gold joins `ae` in 99% of its 3,635 occurrences, `au` in
#: 98% of 1,306 and `oe` in 89% of 380, but `ia` in 12 of 1,868 and `iu` in 8 of 743. A single
#: amount cannot serve both ends of that, which is why the price is drawn from the share.
NUCLEUS_MAX_COST = 20

#: How sharply the price rises as a pair's record falls away from unanimous. An exponent above one
#: keeps a pair the corpus uses both ways cheap while making a pair it never joins expensive, which
#: is what the mixed pairs (`eu` at 59% joined, `ui` at 72%) need if the lopsided ones are to be
#: outbid.
NUCLEUS_EXPONENT = 1.0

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

#: A hexameter eliding a non-enclitic word over what would otherwise be a strong third-foot caesura.
#: Measured 2026-12-14 against the Aeneid with `HIATUS_COST` at eight: at six the six lines whose
#: caesura turns on the elision all agree with gold, and the run gives `line ~ gold` 9,847 and 47
#: gold gaps; at eight two of them turn back into alternatives. Provisional; an older author's
#: profile may also charge the enclitic `-que`.
THIRD_FOOT_CAESURA = 6

#: A final long vowel or diphthong shortened before a following vowel in hiatus (correption).
#: Measured 2026-12-14 against the Aeneid: at zero 8.280 ties; at one 3.211 agrees with gold
#: and no new gap appears, giving `line ~ gold` 9,848 and 44 gold gaps.
CORREPTION_COST = 1

#: A lone lemma's final vowel made long where another reading of the same lemma makes it short.
#: Half a point by default from 2026-12-15, so it only breaks literal ties; measured at one point
#: the rule gains 13 lines on the iambic metron and no Aeneid line, and on Catullus' glycpher
#: 34.6 it makes `magna` `Sw` against the ablative `SS`.
LEMMA_FINAL_COST = 0.5

#: What a noun `-is` genitive pays to be read as an archaic `-īs` accusative plural, the ending
#: Horace uses where another author writes `-ēs`, as `vōcīs` at Odes 3.7.22. The lexicon supplies
#: the accusative plural where Wiktionary lists it, but not for every noun, so the reader offers
#: this counterpart to a genitive reading. Across the 18 current scans, 1,187 candidate lines,
#: measured 2026-12-28: at 0-8 the reading breaks three Catullus glycpher lines for the one Odes
#: line it fixes; at 16, 32 and 64 it fixes Odes 3.7.22 with no loss. The corpus-wide vector prices
#: it out of use at 1000; `knowledge/profile/horace.toml` lowers it to 16.
ACCUSATIVE_IS_COST = 1000

#: What a short vowel before a stop-plus-nasal group in the onset pays to be light, as in `cycnus`
#: or `Procnē`. The heavy by-position reading remains free; a negative amount disables the light
#: reading. The groups are listed in `knowledge/quantity/position.toml`; each light syllable pays
#: this amount, so multiple occurrences in a line add. The normal muta-cum-liquida light reading
#: also costs 0 (`pa|trem`; the split `pat|rem` costs 1). Measured 2026-12-28 across the 18 scans:
#: charges from 1000 down through 0 all fix Odes 2.4.6 and 4.3.20 with no losses, so 0 is the
#: lowest non-losing value at or above the normal light-reading cost.
STOP_NASAL_COST = 0

#: A reading whose lemma is at least 100:1 less frequent than another lemma of the same form in the
#: corpus parse. Three points is one below the four-point unknown-vowel charge, so it is a strong
#: penalty without equalling a reading with no lexical support.
LEMMA_SHARE_COST = 3

#: A long element of a metron that two short syllables fill instead of one.
#:
#: The licence is attested and never marked: Horace resolves one position in 22 of his 366
#: iambic-strophe lines, measured 2026-12-10 against the gold corpus, and gold tags none of them.
#: Lowered from sixteen to six on 2026-12-28: across the 18 current scans, seven and six both
#: gain Epodes 7.1 (`ru|i|tis` against the non-standard `rui|tis` reading) with no gold loss.
#: At seven the two parses tie and the standard reading is taken; six makes it strictly cheaper.
#: The only other line that moves is Catullus 63.54, between two parses that both disagree with
#: gold. The 2026-12-12 fit over both iambic corpora had taken sixteen, where the senarii outside
#: comedy peaked; twelve lost them thirteen lines (8,417 against 8,430), and the Epodes agreed on
#: 323 at sixteen, twenty and twelve. This value is fitted on the 18 scans, not that wider set.
RESOLUTION_LONG = 6

#: The same licence at an anceps element, which is the first foot of a metron: Watson's anapaest,
#: two shorts in the anceps with a long element after them, which the Epodes use four times in 366
#: lines, once on `laqueō` at 2.35, measured 2026-12-12 on the Epodes. Fitted at sixteen with
#: `RESOLUTION_LONG` on 2026-12-12; the 2026-12-28 sweep moved only the long-element amount.
RESOLUTION_FIRST = 16

#: A word-initial `i` or `u` read as a vowel where the letter usually stands for a consonant.
#:
#: `iit` is two syllables and needs it; `uocibus` is `uōcibus` and must not have it. The
#: consonantal reading is the default, so the vowel reading pays for being the exception.
#: Provisional: the price only has to make the consonantal reading the cheaper of the two.
VOWEL_ONSET_COST = 4

#: What a heavy reading at an anceps costs, one amount per position a shape prices.
#:
#: The meter admits either weight at an anceps, so a parse that writes the heavy one claims more
#: than the meter does, and a token charge makes the light reading the cheaper of two otherwise
#: equal parses while staying visible in the score. The Epodes' first and third metra in the
#: trimeter and the first metron in the dimeter are priced; the dimeter's second metron and the
#: line close are left as `x`, and the trimeter's second metron was retired after pricing it lost
#: three Epodes lines with no gain elsewhere and gold filled it heavy in 102 of 165 aligned lines,
#: measured 2026-12-20. The hexameter prices none: its only anceps is the line's last position,
#: where the syllable's own weight stands and the report does not compare it. Ablated 2026-12-13:
#: zeroing the six then-priced positions costs the Epodes ten lines of agreement; leaving each
#: word's final syllable unpriced costs the same ten, and both together eighteen, so the two
#: claims share two lines and neither carries the other.
ANCEPS_HEAVY_FIRST = 1
ANCEPS_HEAVY_REST = 1
ANCEPS_HEAVY_OPEN = 1
