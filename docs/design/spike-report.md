# Spike — scanning a hexameter line

**Status:** in progress, figures measured 2026-12-01. Two harnesses carry it: `spike/oracle_budget.py`
measures where a word-level analysis loses its lines, and `spike/hexameter.py` with
`spike/scan_aeneid.py` is the scanner and its measurement. Nothing here is approved for `main`.

Every figure below was taken on 2026-12-01 from the gold artefact at `/tmp/autoscan-gold2`, the
lexicon at `/tmp/autoscan-lexicon-full` and the pedecerto Aeneid at
`datasets/allpedecertoscans/VERG-aene.xml`. `docs/handoff.md` records how to rebuild the first two,
and `docs/data.md` records what the third may be used for: it is an evaluation oracle only, and
nothing derived from it is published.

The corpus's own scansions are called *gold* throughout. Gold is a human scansion and is treated as
an opinion, not as truth, which is why the experiment carries a second opinion beside it.

## 1. What a word-level analysis loses

Each line's weight sequence was built with progressively less oracle, and matched against the
hexameter definition: five feet that are a dactyl or a spondee, then a heavy syllable and an anceps.
The slice is the 2,000 hexameter lines of Ovid's *Metamorphoses* and Vergil's *Aeneid* that come
first in the artefact's order.

| weight sequence built from | lines legal | share |
|---|---|---|
| gold's own divisions, weights and elisions | 2,000 | 100.0000% |
| gold's divisions, the quantity code's weights | 100 | 6.5703% of 1,522 |
| the cheapest division and weighting the lattice offers | 95 | 6.2418% of 1,522 |

The template is right, since every line in the slice is legal when the analysis is handed gold's own
answer. The word-level analysis, taken at its cheapest, produces a legal hexameter for one line in
fifteen. The cause is visible in a single word: `nova` is cheapest as `no|ua`, because M1's lattice
admits the `u` as a vowel and M2 then reads `ua` as a diphthong, which is heavy; gold scans `no|wa`,
two lights. Nothing at the word level prefers one reading and only the line can decide, which is
M2's claim that division and weight must be chosen together, priced.

## 2. The scanner

`hexameter.py` composes the two things M1 and M2 supply separately: the divisions and weightings a
word admits, and the template. The template is held as its 64 concrete readings — five feet of two
or three positions, then a heavy syllable and an anceps — and the search keeps, at each word and
each position of the template, only the cheapest way of arriving there. Cost is additive, so a
partial best is safe to discard and the work stays linear in the words of a line. Division and
weight are therefore settled by one decision, which is the point of the exercise.

A word's last syllable keeps an open weight, because its weight depends on what follows it, so the
reader finishes that syllable against the consonants of the next word. When the next word begins
with a vowel or `h`, a word-final consonant belongs to that vowel's syllable and does not close the
one before it: `et altō` scans `e-tal-tō` and `prīmus ab ōrīs` scans `prī-mu-sab ō-rīs`, so `et` and
the last syllable of `prīmus` end light. The search therefore carries whether the word that follows
is expected to leave no syllable behind, which is what happens when it elides entirely, or when the
word before it prodelides into it.

Elision is inferred rather than read from gold, in three kinds kept apart per syllable. Gold's own
marks settle the rule: all 5,405 elisions it records in the Aeneid are the word's last syllable,
whose last vowel letter is one of `a`, `e`, `i`, `o` and `u` with nothing after it but `m`, before a
word beginning with a vowel (5,028) or `h` (377). That covers a diphthong-final word as readily as a
single vowel, and gold elides both: `quae` before `in` at 1.109 loses its syllable. A standard
elision lets the consonants that stood before the lost vowel close the syllable before it, so
`multum ille` gives `mul-til-le` and `multum` is heavy. Prodelision runs the other way: `data est`
scans `da-tast`, the host keeping its own vowel and taking the consonants of `est` as its coda. The
enclitic `-que` elides like a standard vowel and is recorded apart, because the word break it stands
at is claimed to survive; that claim is testable against pedecerto's caesura codes and is not tested
yet.

A line is reported as `ok`; as `hypermetric` when one syllable stands beyond the template's longest
and the rest fills it; as `partial` when the whole line fills a prefix of the template; and as
`unscannable` when no reading keeps the template alive. A fragment of verse is therefore a `partial`
and a failure is `unscannable`, so the two are never confused.

## 3. What it scores

All 9,896 lines of the Aeneid, scanned in 35 seconds. The line is the unit the scanner is judged on:
a line either ends up with the weights the oracle gives it or it does not, and a word-level share can
look healthy while a line carries one error that moves every weight after it.

| | lines | share |
|---|---|---|
| `ok` | 9,775 | 98.7773% |
| `hypermetric` | 34 | 0.3436% |
| `partial` | 55 | 0.5558% |
| `unscannable` | 32 | 0.3234% |
| weight sequence agrees with gold, anceps free | 8,532 | 86.2167% |
| weight sequence identical to gold | 5,570 | 56.2854% |
| syllable count agrees with gold | 8,615 | 87.0554% |
| weight sequence agrees with pedecerto, anceps free | 8,486 | 85.7518% |
| syllable count agrees with pedecerto | 8,556 | 86.4592% |
| gold agrees with pedecerto | 9,784 | 98.8682% |

The last position of a line is an anceps, which admits either weight, so the agreement rows leave it
out: a scanner is not wrong to call a line-final syllable heavy where the meter allows it to be
light. Counting that position as well gives the stricter figure beside each one.

The two oracles agree with each other on 98.87% of lines, so no scanner can be right about the
remaining 1.13% of lines under both, and the distance between 86% and 99% is the scanner's rather
than the corpus's. That the two independent oracles sit within half a point of each other against
the scanner's answer is also the check that the measurement is not an artefact of either.

Elision is stated per syllable and per site rather than per word, because it is the one phenomenon
the scanner infers rather than looks up. Against gold: 5,389 elisions against 5,405, of which 5,370
fall on the same word, so precision is 99.65% and recall 99.35%. Against pedecerto, which names the
same phenomenon in its `mf` attribute without reference to gold: 5,161 sites agreed, 122 the scanner
elides alone and 122 it alone leaves whole, so precision and recall are both 97.69% on a second
opinion.

Underneath those line figures, the diagnosis. 63,767 words, of which 97.13% of the weight positions
compared agree, and 2.30% have the wrong syllable count. The count is the figure that moves a line,
because a count that differs shifts every weight after it: 782 words come out with fewer syllables
than gold gives them and 346 with more.

Of the 8,532 lines that agree, 2,962 differ only in the final position, which the meter leaves open.
The 1,364 that remain are where the scanner is wrong, and they split by where each line first
diverges from gold: 1,332 lines diverge in a word's syllable count or a weight, and 32 have no parse
at all. The count is the dominant cause, which is what the price experiments in §4 were about.

A second artefact does better than any price can, because it answers the question the prices were
approximating. Recording the syllable count the corpus uses each hard form with, on 1,000 forms and
with the work being scanned left out of the mining, fixes 176 of those lines and breaks 8, for 87.96%
against gold and 87.44% against pedecerto. §7 states it.

## 4. What the scanner had to be told

`quantity.weightings` does not add the division's own cost to a weighting, so a division the lattice
ranks cheaply arrived at the decoder free. Two of them matter. The lattice offers a joined nucleus
for any vowel pair at the price the profile sets, and M1 prices a consonantal `u` or `i` at zero
against one for a vocalic one. The first made `Ītaliam` three syllables for nothing; the second made
every `u` before a vowel a glide for nothing.

Both had to be priced by the decoder, and the price is not a detail. Book 1 scores 57.80% of lines
against gold when an interior glide costs one and 83.33% when it costs two, and the whole Aeneid
moves with it. A zero price leaves 309 of the 1,121 words whose `u` gold reads as a vowel still
right, and 4,341 of the 4,772 whose `u` gold reads as a consonant; charging two leaves 959 and
4,344. The trade is 650 words won for 3 lost, and the reason is that the template admits thirteen
syllables as readily as seventeen, so nothing but the cost protects a syllable count. A price of
three or four changes fewer than two lines in a book.

Where the letter stands matters more than which letter it is. A `u` or `i` that opens a word is a
consonant in the overwhelming majority of cases, *uērus*, *uentus*, *uia*, *iam*, and one inside the
word is a vowel more often than not, *maria*, *Ītaliam*, *fuit*. Charging the same for both positions
cost 63 lines, so the opening glide is free and the interior one costs two.

The same arithmetic forced the elision licence to be priced rather than assumed: an elision costs 1,
a hiatus costs 3, and prodelision costs nothing because it is the expected analysis where it applies.
These are decoder prices and not evidence. Nothing in §4 is a statement about Latin; it is a
statement about which reading a scanner should prefer when the meter has nothing to say.

## 5. The two oracles

**Gold** is per syllable: each syllable carries `weight` (`long`, `short`, `elided`, `unk`), a
`resolution`, the `features` that license the weight and the raw tokens behind them. A scansion is
compared with it per word, and a disagreement names which of the two said what.

**Pedecerto** is an independent second opinion, read from
`datasets/allpedecertoscans/VERG-aene.xml`. Each word carries `sy`, which is a run of foot numbers
with a slot letter after each — `1A1b1c2A` is four slots and not one — where `A` is the arsis, always
a longum in dactylic verse; `T` is the thesis, a single longum forming a spondee with the arsis; `b`
and `c` are the two breves of a dactyl; and `X` is the line-final anceps. A foot is therefore `Abc`
or `AT`, a line's last foot is `AX`, and a word's slots are its scansion position by position. The
`wb` attribute names the caesura: `CF` a word break after the first breve, `CM` after the arsis, and
`DI` a diaeresis after a spondee's thesis or a dactyl's second breve. The `mf` attribute names a
figure, and its three values are elision (`SY`), prodelision (`PE`) and hiatus (`HI`), which is what
makes it a second opinion on elision.

That encoding gives the elision comparison in §3 without consulting gold. It also makes the elided
`-que` testable rather than merely claimed: a standard elision consumes the word break it stood at,
so the break cannot carry a caesura, and an elided `-que` is claimed to leave the break standing.
Pedecerto records a `wb` code against the word, so its own judgement can be read off the file and
compared with that claim. That test is not run yet.

Its licence is CC BY-NC-ND 4.0, so it is an evaluation oracle only: nothing derived from it may be
published, which `docs/data.md` already records.

## 6. Where the remaining errors are

The largest single class is `cui`, on which 42 lines first diverge. The profile has no `ui` nucleus,
so the monosyllable gold reads is only reachable by joining the two vowels, which the decoder
charges for, while `cu|i` is cheap; the same holds for `seu` and `ceu` at 14 and 12 lines.

The next class is a word-final consonant before a vowel-initial word: `circum`, `urbem` and `fātur`
account for 25, 24 and 23 lines, and the pattern is that the scanner lets the final `m` or `r` open
the next syllable, which makes the syllable light, where gold keeps it heavy. Gold's own practice
here is not uniform, which is why this is a decision rather than a bug. Counting every word-final
consonant before a vowel-initial word in the Aeneid, and the weight gold gives that syllable:

| final | heavy | light |
|---|---|---|
| b | 8 | 198 |
| c | 602 | 15 |
| d | 76 | 145 |
| l | 7 | 111 |
| n | 281 | 338 |
| r | 94 | 1,124 |
| s | 3,090 | 3,045 |
| t | 980 | 2,410 |
| x | 232 | 0 |

A long vowel in the syllable makes it heavy whatever the consonant does, so these counts overstate
the cases where position alone decides. Even so the shape is clear: `b`, `l`, `r` and `t` are usually
resyllabified, `x` never is, and `c`, `n` and `s` are genuinely divided. The scanner implements
resyllabification as a law, which is right for the majority and wrong for the rest; it should be a
priced choice, and the price is a phonology decision that belongs in the M3 note rather than a
number to tune here.

The third class is the internal glide itself, where gold and the scanner disagree about one vowel in
a word: `Teucrōs` and `Trōjae` at 19 and 17 lines, where gold reads the `u` or `i` as a glide and the
scanner reads a vowel. These are the words the price in §4 is a compromise over, and no single price
can settle them, because the same letter is a consonant in `saevus` and a vowel in `Troia`.

The 32 lines with no parse at all are where the scanner's readings cannot fill the template even as a
prefix. 1.547 and 4.620 are the shape: an elision is taken where gold takes none, or the reverse, and
the line's length then falls inside the template's range but in the wrong places. They are reported
rather than forced, which is what the four-status scheme is for.

## 7. The counts the corpus keeps

The prices of §4 are a proxy. A glide costs two because *uērus* is usually consonantal, but the real
question is not what a letter usually does; it is how a poet uses this word. That is a fact about the
form, it is measurable, and it is what the corpus is full of. `counts.py` records it: for each form
whose letters leave the syllable count open, the count the corpus uses it with, the tokens it rests on
and how uniform the practice is.

The record is deliberately weak. It states no vowel quantity and no syllable weight, only how many
syllables the form occupies, which is exactly the question the spelling leaves open and exactly what a
line breaks on. It records nothing for a form whose letters settle the count, and nothing for a form
the corpus uses two ways: `Troia` is two syllables in twenty-seven lines and three in nine, and a
record that picked one would be inventing a fact.

Mining the corpus outside the Aeneid gives 34,718 hard forms over 268,761 tokens. The artefact takes
the thousand most frequent that appear at least twenty times with 95% of those tokens at one count,
which is 130,134 tokens in 86 KB. Against the Aeneid, which was left out of the mining:

| | lines with gold | share | lines with pedecerto | share |
|---|---|---|---|---|
| before the counts | 8,532 | 86.2167% | 8,486 | 85.7518% |
| after the counts | 8,705 | 87.9648% | 8,653 | 87.4394% |

Line by line, 176 lines that agreed with neither oracle now agree with both, and 8 that agreed with
both now agree with neither. The wrong syllable count falls from 2.30% of words to 1.94%. Doubling the
artefact to the 2,102 forms the thresholds allow fixes another 43 lines, so the thousand carries most
of what the evidence offers and the tail is thin.

It enters as a price rather than a filter, at ten per syllable of difference, and the sweep is what
justifies that. Charges of 2, 4, 6, 10 and 16 give 8,647, 8,668, 8,674, 8,705 and 8,708 lines, and a
charge of 100, which is a filter in all but name, gives 8,709. The curve flattens at ten and a filter
buys one line, so the artefact never removes a reading: a form the corpus uses one way may still be
used another in a line whose metre leaves no choice.

What the artefact cannot reach is 183 of the failing lines, whose forms appear nowhere else in the
corpus: `Trīnacriī`, `Anchīsiadēs`, `Mnēsthea`, `Euandrus`, `Euryale`, `Typhōia` and the like, Greek
names and rare compounds. That is the residue the next route has to take, whether by lemma, by
morphology or by a rule for names, and it is smaller than the class the counts removed.

## 8. What this says for M3

The first finding is that the shape works. A scanner that only composes what M1 and M2 already
produce, with no meter-specific knowledge beyond the template itself, agrees with two independent
oracles on 86.2% and 85.8% of lines, and every line it claims to have scanned is a legal hexameter.
Of the lines that disagree, 2,962 differ only in the position the meter leaves open.

The second is what the interface between lattice and decoder has to expose, and it is three things
rather than one. A word's last syllable has no weight until the line gives it one, so a reading must
carry the syllable open. Whether the next word leaves a syllable behind changes that weight, so the
search needs one word of lookahead and a way to say that a word is silent by its own elision or by
the word before it. And the division carries a cost that `quantity.weightings` does not add, so a
decoder that takes `Weighting.cost` alone is reading an incomplete price. All three were discovered
by measuring, which is the argument for the M3 note stating them rather than leaving them to each
consumer.

The third is that the template is a weak constraint. Thirteen syllables are as legal as seventeen, so
a scanner can always absorb an error by shrinking or stretching somewhere else; cost is what protects
the analysis, which is why a lattice that prices a glide at zero hands the decoder a licence to
shrink a line. This is the same claim as §1 from the other side, and it is now quantified: 63 lines in
one book turn on how a single consonant price is set.

The fourth is about elision. Its three types are implemented and recall 99.35% of gold's sites and
97.69% of pedecerto's, from a rule inferred rather than read. Prodelision, though, is chosen on two
lines only. Where it applies, the standard reading of the host's final vowel and the prodelided
reading give the same weights and the same syllable count, so nothing but the bookkeeping
distinguishes them, and gold's own bookkeeping is a third convention again: it drops the host's
syllable and keeps `est`, where this scanner keeps the host and drops `est`. The type exists and is
recorded, and what it is for is the caesura question rather than the weight.

The fifth is that the corpus can answer the question the costs were guessing at, and that the answer
is cheap. A count per form, stating nothing but how many syllables a word occupies, is worth more than
every price in §4 put together: 1.75 points of line agreement for an 86 KB file, mined in sixteen
seconds, from forms the corpus uses plainly. Two things follow for M3. The knowledge belongs in the
evidence ladder beside the lexicon rather than in the decoder's costs, because it is a fact about the
word and not a preference about readings. And the artefact has to be mined on the training half and
measured on held-out works, since the form a poet uses one way is exactly the form the corpus will
confirm.

## 9. Next

1. The caesura test, using pedecerto's `wb` codes: whether a standard elision removes the word break
   a caesura needs, and whether an elided `-que` leaves it standing. The record already holds the
   break each elision stood at.
2. The licence ledger and the affordance profiles that
   [`licences.md`](licences.md) proposes, which the scanner's records can carry without new analysis.
3. The hard regime: a thousand lines of iambic senarius and trochaic septenarius from Plautus, where
   resolution, iambic shortening and hiatus all operate, and where the same scanner should fail in
   ways that name the phonology it lacks.
4. The comparison of plan §7 — per-word analyses against a character-level automaton — once there is
   a scanner to compare.




