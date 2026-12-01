# Licences, affordance profiles and confidence

**Status:** proposal, written 2026-12-01, not scheduled and not approved. No code implements it and
no milestone owns it. It is recorded because the scanning experiment of
[`spike-report.md`](spike-report.md) already produces the evidence it would need, and because the
questions it answers are the ones a reader of a scansion asks first: what did the scanner have to
permit to reach this reading, does this author permit it, and how much of the answer is evidence.

## 1. The three questions

A scansion answers which weights a line has. It does not answer three things that a reader needs. The
first is *what was permitted*: two readings of one word may differ by a single vowel length, and a
scansion that reports only the length has thrown away the fact that the length was a choice. The
second is *whose habit it is*: a practice that is normal in one author or period and marked in another
is the kind of statement a metrical profile should be able to make, and it cannot be made from lines
taken one at a time. The third is *how much to trust the answer*: a scansion derived from evidence
and a scansion derived from a template that had to be satisfied are different claims, and the
difference does not show in the weights.

## 2. What the scanner already knows and throws away

Every reading the search chooses carries the rules that produced it, in `Option.rules`, and the
division that induced it, in `Option.cuts` and `Division.roles`: which letter was read as a glide,
which two vowels were joined, which rule closed a syllable, which lexicon entry licensed a vowel's
length. The elision record already names the phenomenon and the word break it stood at. The lexicon
already names the lemma, the part of speech and the grammatical tags behind a reading. All of it is
computed and then discarded when the costs are added into a single number.

## 3. A licence ledger

The unit should be one departure from what the evidence alone would have said, not one unusual
reading:

```python
class Licence(StrEnum):
    GLIDE = 'glide'                    # a vowel letter read as a consonant
    SYNIZESIS = 'synizesis'            # two vowels read as one nucleus
    ELISION = 'elision'                # a final syllable lost before a vowel
    PRODELISION = 'prodelision'        # a following est losing its vowel
    HIATUS = 'hiatus'                  # an elision declined
    POSITION = 'position'              # a syllable made heavy by the consonants around it
    FINAL_M = 'final_m'                # a final -m kept and closing the syllable
    UNKNOWN_VOWEL = 'unknown_vowel'    # a length nothing stated, so the meter chose
    RESOLUTION = 'resolution'          # one long position filled by two breves (comic meters)

@dataclass(frozen=True, slots=True)
class Mark:
    kind: Licence
    word: int                    # which word of the line
    syllable: int                # which syllable of that word
    cost: int                    # what the decoder charged for it
    overruled: str               # the reading that was overruled, or '' when none spoke

@dataclass(frozen=True, slots=True)
class Ledger:
    marks: tuple[Mark, ...]
    margin: int                  # the cost gap between the best parse and the second best
```

A line carries a ledger beside its scansion, and the two are separately readable. The `overruled`
field is what makes a profile possible: without it a licence says only that something unusual
happened, and with it a licence says that the lexicon said one thing and the meter another.

## 4. Affordance profiles

Aggregating ledgers gives the statements a metrical profile is for. The key has to contain the word's
identity rather than its spelling, because a habit belongs to a lemma and not to an inflection:
`(lemma, pos, kind, overruled)` collapses *teucri*, *teucro* and *teucrorum* into one habit, which is
what a reader means by saying that an author scans the Teucrians in a particular way. The surface form
is then the drill-down rather than the aggregate, so nothing is lost and the noise is contained.

Two rules keep an aggregate from becoming noise. A profile reports a habit only where the denominator
is large enough to be worth stating, and only over the sites where the evidence was silent or divided:
a licence taken once in a word the lexicon knows outright is more likely a scanner error than a poet's
preference, and saying so is the honest reading of it. And a profile is an artefact rather than
knowledge, like the lexicon: it is built locally, it names the corpus and the run it came from, and it
is not committed.

## 5. Confidence

Confidence follows from the ledger without a second model. A syllable is *evidenced* when no licence
touches it. It is *licensed* when a licence was taken and the second-best parse used a different one,
because then the meter had a real choice. It is *forced* when every legal parse needed a licence, so
the meter decided and the evidence did not. It is *guessed* when a vowel's length was unknown and both
weights were offered. A line takes the worst mark in its ledger, and `margin` is reported beside it,
because a margin of zero means the scanner chose arbitrarily between two readings it could not tell
apart.

Legality is not a substitute for this. In the Aeneid run, with a glide priced at nothing, 812 of the
1,121 words whose `u` gold reads as a vowel came out wrong while the lines containing them stayed
legal, because the template absorbed each error by shifting a weight elsewhere. A confidence measure
built on the scanner's status alone would have called those lines clean.

## 6. Inducing a named phenomenon from anomalies

The end this points at is not a profile of the phenomena already known but the discovery of one that
is not yet named. Iambic shortening is the worked example: no rule in the knowledge base produces it,
a scanner of comic verse will therefore produce anomalies wherever it applies, and the anomalies are
the evidence from which the rule can be stated.

The loop has five steps, and each of them is already computable.

1. **Scan and collect.** For every line, take the ledger of the parse that was chosen. Where no parse
   exists at all, take the cheapest reading per word and the point at which the template failed.
2. **Isolate the anomalies.** A word is anomalous when no evidenced reading fits the meter but some
   licensed reading does, and when the same word is scanned differently in different lines. A long
   vowel that the lexicon states and the meter will not have is the shape: the licence records the
   disagreement rather than hiding it.
3. **Cluster the anomalies** by lemma, by the vowel's position in the word, by the syllable before it,
   and by the metre. Iambic shortening would emerge as a cluster with a sharp description: a long
   vowel or a final consonant made short after a short syllable, at the start of a word or in its last
   syllable, in comedy and not in dactylic verse.
4. **State the candidate rule** in the same form as the existing ones, with its condition and its
   count, and run the scanner again with the rule in the knowledge base and again without it.
5. **Keep it only if it pays.** A rule earns its place when it improves held-out lines and does not
   damage the lines it was not derived from, which is the standard every other piece of knowledge in
   this project is held to.

The reason to write the licence ledger rather than a list of odd words is that steps 2 and 3 need to
know what was overruled. An anomaly without its overruled reading is a word that looks wrong; with it,
it is a hypothesis about a phonological process.

## 7. What it would cost, and what it needs before it is built

Recording the ledger is the cheap part. Everything it holds is in memory when a line is scanned, so
the JSONL record grows by a few fields per word and nothing else changes. The profile is a separate
artefact built from those records, and the confidence marks are a function of the ledger alone, so
neither needs the scanner to change again.

Two things need a decision before a profile exists as anything but a report. The first is circularity:
a profile of what an author permits, mined from that author's scansions and fed back as a prior,
confirms itself. `splits/transfer.toml` is the instrument, since a habit mined on the training half can
be tested on held-out works, and the M2 gate already works that way. The second is what a profile is
for: a report to be read, or a prior that changes the scanner's costs. Those are different products
with different risks, and the report is the one that can be built without deciding anything.

When either becomes a decision about the project rather than a proposal, it needs an ADR, because
whether knowledge about an author may enter the analysis is exactly the kind of question the project
records.

## 8. Questions this raises

1. **Whether a licence belongs to a lemma or to a form.** A glide in *Troia* is a fact about a name;
   iambic shortening is a fact about a metrical position. The `overruled` field can hold both, but the
   aggregate may need two keys.
2. **Whether the margin is worth carrying.** It doubles the search's bookkeeping for a number that only
   a confidence measure reads.
3. **Whether a profile may be a prior.** §7 states the two answers and what each costs.
4. **Whether confidence should be per syllable or per line.** A line's worst mark throws away the fact
   that one licence in ten syllables is not the same as one in three.
5. **Whether the anomalies of step 2 are the right starting point for induction**, or whether the
   corpus's own `raw_features` marks, which name a licence where a human took one, are the better
   teacher. The two can be compared, since gold marks 135 such syllables in the Aeneid: 49 diastoles,
   35 synizeses, 23 hiatuses, 21 hardenings, 3 systoles, 3 semihiatuses and 2 correptions.


