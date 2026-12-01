# M2 — morphology

**Status:** implemented 2026-12-01, from a note approved the same day by the project lead. This note extends
[`m2-quantity.md`](m2-quantity.md), whose §1 item 4 promises "a morphology fallback, which
derives a regular form's nuclei from a lemma and its principal parts when the form itself is not
indexed", and whose §6 rank 3 places it below both dictionaries and above Allen's rules. Everything
here inherits that note's vocabulary: a vowel is long or short, a syllable is heavy or light, and a
macron marks only a vowel whose length is certain (ADR 0003).

## 1. What the module is for

The lexicon answers for a form when a dictionary lists it. It cannot answer for a form no dictionary
lists, and 4,253 of the 29,298 held-out word types are of that kind. Most of them are not exotic: they
are ordinary inflections of ordinary words, spelled with an enclitic or built on a stem whose lemma
both dictionaries know. The morphology derives a length for those forms from the lemma and the
ending, so that a form the dictionaries lack is not silent.

The module derives lengths; it does not decide a word's identity. It offers readings at a cost, and
the ranking already in `quantity.py` puts them below both dictionaries, so a derived reading can only
speak where the dictionaries are silent and can never displace an answer either of them gives.

## 2. What the corpus contains, measured 2026-12-01

Every figure in this section was taken against the gold artefact whose `gold.jsonl` digests to
`5b443da823ef4bb7`, the lexicon artefact whose `lexicon.jsonl` digests to `27c16aa9…` (76,010 keys,
189,887 readings, built as [`m2-quantity.md`](m2-quantity.md) §10 records), and the Wiktionary index
at `~/.local/share/wikt/index.sqlite`.

**Where the silence is.** Of the 29,298 held-out types, 4,253 have no reading, which is 14.52% of
types. Of those 4,253:

| condition | types | share of the silent |
|---|---|---|
| an indexed lemma whose key is a proper prefix of the form | 3,645 | 85.70% |
| … and that lemma already has a lexicon reading | 3,354 | 78.86% |
| the form ends in `-que`, `-ve` or `-ne` and the remainder is in the lexicon | 2,308 | 54.27% |
| … the remainder is itself reachable by stem | 169 | 3.97% |

**Two thirds of the silence is enclitic merging.** 2,438 of the 4,253 end in `-que`, 219 in `-st`, 101
in `-ne` and 87 in `-ue`, which is the `-ve` that normalises to it. The corpus writes the enclitic as part
of the word and divides it as its own syllable, so `abitusque` is `a|bi|tus|que` and the form is a
regular inflection plus one syllable.

That segmentation is not this module's decision. Whether a token is a host plus a clitic is a question
about spelling and lemma identity, and it is answered by the splitter that
[`m2-clitics.md`](m2-clitics.md) designs, which returns the host and the clitic separately and ranks its
readings. The morphology consumes that answer: it derives a length for the host and appends the
clitic's own length from the clitics table. The measurement above is the reason the splitter comes
first, and the reason its false-positive risk matters: a splitter that took `disquisitione` apart would
hand this module a host that is not the word.

**The index does not carry the lemma's marks.** Of its 826,816 distinct lemma keys, 10 carry a
combining macron or breve. A lemma's lengths therefore cannot be read from the index's lemma table;
they come from the lexicon's readings for the lemma's key, which are built from the index's own
inflected forms and from Lewis & Short's marked headwords. That is why the module needs the lexicon as
an input rather than the index alone.

**What remains out of reach.** 899 silent types have no indexed lemma behind any prefix of the form,
and a further 291 have one whose key the lexicon does not answer for. Those stay silent, and the
module's job is to keep them countable rather than to invent something for them.

## 3. Scope, and the boundary with M3

In scope: a form built from a stem plus an inflectional ending.

Adjacent but not here: a form built from a form plus an enclitic. The splitter that
[`m2-clitics.md`](m2-clitics.md) designs separates the two, and this module derives a length for the
host it returns; nothing in this module recognises a clitic.

Out of scope, and left to `phonology` at M3: the `-st` contraction (`abductast` is `abducta est`, where
a vowel is lost rather than a syllable added), prodelision, synizesis, and any form whose identity
depends on a vowel being removed. Out of scope also: Greek, whose lengths the script states and which
needs no derivation to be readable, and any form the index does not connect to a lemma.

The distinction is the same one [`m2-quantity.md`](m2-quantity.md) §7 draws: M2 offers lengths for the
nuclei M1 produced and does not decide which letters are nuclei.

## 4. Interface

The module is `corpus.morphology`, which builds the artefact, and `quantity.Morphology`, which already
exists to read it. The analysis path gains no I/O: the artefact is built once, and the analyser loads
it into the immutable mapping `Morphology` already holds.

```python
@dataclass(frozen=True, slots=True)
class Ending:
    """One inflectional ending, with the lengths it carries."""
    text: str                       # normalised, e.g. 'arum'
    lengths: tuple[Length, ...]     # one per vowel letter of the ending
    slot: str                       # 'genitive plural', 'present infinitive', ...
    pos: frozenset[str]             # the parts of speech that take it; empty means any
    count: int                      # attestations in the index; 0 for a curated entry
    source: str                     # 'index, mined 2026-12-01' or a citation

@dataclass(frozen=True, slots=True)
class Endings:
    """The endings in force, longest first."""
    def matches(self, key: str) -> tuple[tuple[Ending, str], ...]: ...
        # each ending that *key* ends with, with the stem it leaves

def load_endings(path: Path) -> Endings: ...

def derive(
    key: str, lexicon: Lexicon, endings: Endings, lemmas: Iterable[str]
) -> tuple[Reading, ...]: ...

def build_morphology(
    index: Path, lexicon: Path, endings: Path, vocabulary: Iterable[str] | None, out: Path
) -> MorphologyManifest: ...
```

The artefact is `morphology.jsonl` plus `manifest.json`, in the same shape as the lexicon artefact and
for the same reason: generated, recorded by digest, never committed. A `Morphology.load(path)` reads
it, so `quantity.weightings` needs no change beyond the `morphology` argument it already takes.

The knowledge file is `knowledge/quantity/endings.toml`, committed, each entry carrying the count that
supports it and a citation where a decision was taken by hand. It follows
`knowledge/syllabify/latin.toml`: a table mined from evidence, committed because it states a rule about
the language, with the count that justifies each row.

## 5. Invariants

1. **A derived reading never outranks a dictionary.** It costs `MORPHOLOGY_COST` (2) where a
   Wiktionary reading costs 0 and a Lewis & Short reading 1, so it speaks only where both are silent.
2. **A derived reading is provisional, and provisional means unmarked.** `Reading.provisional` is set,
   and no output ever writes a macron on a length that came from a derivation, because a derivation
   licenses a weight and not a certain vowel length (ADR 0003).
3. **Every derived reading is attributable.** It names its lemma, the ending it used, and the count
   behind the ending, so the audit of [`m2-quantity.md`](m2-quantity.md) §10.1 can be repeated on it.
4. **No stem shorter than three letters.** A two-letter stem matches too much, and a derivation from
   it would be a guess wearing a citation.
5. **Irregular forms are not invented.** The ending table is a closed list and the lemma must be one
   the index holds; `tuli` derives nothing because no ending of `fero`'s paradigm produces it.
6. **Ambiguity is kept, not resolved.** Two lemmas that both fit are two provisional readings, and the
   measurement counts the vowels they divide.
7. **Determinism and purity.** The same inputs give the same readings in the same order, and the
   analysis path reads no global state.
8. **The artefact is not built from the works it is measured on.** Derived readings are built for the
   corpus vocabulary and measured on the held-out works, as [`m2-quantity.md`](m2-quantity.md) §5.7
   requires of the lexicon.

## 6. Algorithm

**Mining the endings.** For every (form, lemma) pair the index holds, the stem is the longest common
prefix of the two and the ending is what the form has beyond it. The ending's lengths are the lengths
the form states for the vowels inside the ending, read by `corpus.lexicon.form_lengths`. An ending is
kept when it is attested at least twenty times and every attestation agrees on its lengths; an ending
whose attestations disagree is dropped rather than averaged, because a disagreement is evidence that
the ending is not one thing. No enclitic appears in this table: `-que`, `-ne` and `-ve` are the
splitter's, and this module receives a host and a clitic already separated.

**Projecting a reading.** For a key with no lexicon reading, each ending the key ends with is tried,
longest first, and each leaves a stem. The lemma is the shortest key in the index's lemma table that
starts with that stem and whose part of speech the ending admits. The derived lengths are the lemma's
reading's lengths for the vowels of the stem, followed by the ending's lengths; a lemma reading that
does not cover the stem's vowels is not used. Each combination of lemma and length pattern becomes one
`Reading` with `source='morphology'`, `provisional=True`, and an evidence string naming the lemma, the
ending and its count.

**The enclitic case** belongs to the splitter. A token the splitter reads as a host plus a clitic is
derived from the host and the clitic's own length appended, and no ending in this module's table states
an enclitic. The splitter ranks `abitus` + `que` above nothing else for `abitusque` because the whole
token is unattested, and ranks the whole token above the split for `usque` because it is attested, so
the two cases never reach the derivation together.

**Ordering and bounds.** Readings are ordered by the length of the lemma key, then by the lemma, then
by the ending's text, and a key yields at most eight. A key that would yield more is counted as
truncated, in the same way the M1 lattice counts a cut at the bound.

## 7. Failure modes

Each is a named outcome, counted in the manifest, never a silent guess.

| condition | outcome |
|---|---|
| no ending in the table matches | nothing derived; the key stays silent |
| the stem is shorter than three letters | nothing derived, counted as `short_stem` |
| no indexed lemma starts with the stem | nothing derived, counted as `no_lemma` |
| the lemma is indexed but the lexicon has no reading for it | nothing derived, counted as `no_lemma_evidence` |
| two lemmas fit | both derived, the ambiguity counted |
| the lemma's reading does not cover the stem's vowels | that lemma is skipped, counted as `unaligned_lemma` |
| the ending's attestations disagree on length | the ending is not in the table at all |
| the form ends in `-st` | not derived; `phonology` owns the contraction |
| the form would yield more than eight readings | the first eight are kept, the key counted as `truncated` |
| the key already has a dictionary reading | nothing is derived for it; the artefact holds derivations only where the dictionaries are silent |

## 8. Test plan

Unit tests, one per rule, on a toy index and a toy lexicon so that each states its own evidence:

- **mining**: a lemma with three attested forms yields the endings the forms show, with their lengths
  and counts; an ending attested with two different length patterns is absent from the table;
- **projection**: `rosārum` yields short, long, short from `rosa` plus `ārum`, and `dominōrum` yields
  short, short, long, short from `dominus` plus `ōrum`;
- **the enclitic**: `rosāque` yields short, long, short, with the clitic's `e` short and the host's
  lengths unchanged; the host comes from the splitter, and a token the splitter leaves whole is derived
  as one word;
- **the irregular**: `tuli` yields nothing although `fero` is indexed, and the outcome is `no_lemma`;
- **the short stem**: `amor` and `amo` share the stem `am`, and no derivation is attempted from it;
- **the ranking**: where a dictionary reading exists, it wins at cost 0 against the derived reading's
  cost 2, and the derived reading is still present among the weighting's alternatives;
- **provisional is unmarked**: a derived long vowel never produces a macron in output, and the macron
  invariant test of [`m2-quantity.md`](m2-quantity.md) §9 still passes with the morphology in force;
- **ambiguity**: two fitting lemmas produce two provisional readings and one divided vowel;
- **the bound**: a key with more than eight derivations keeps eight and is counted as truncated;
- **purity**: the same inputs give the same readings, in the same order, twice.

The measurement is a command, in the form §9 of the quantity note established:

```
autoscanner build-morphology --index ~/.local/share/wikt/index.sqlite --lexicon LEXICON \
    --endings knowledge/quantity/endings.toml --vocabulary vocab.txt --out MORPHOLOGY
autoscanner quantity-coverage --artefact ARTEFACT --lexicon LEXICON --morphology MORPHOLOGY \
    --split held-out
```

## 9. Gate

The quantity note's gate gains one row, measured on the held-out works against the same artefact
digests:

| | |
|---|---|
| derived coverage | the share of the 4,253 silent held-out types that gain a reading, against the 3,354 that §2 says are reachable |
| derived accuracy | the share of determinable vowels the derived readings get right, reported apart from the dictionaries' figures so that a bad derivation cannot hide inside a good total |
| silence | the silent share of held-out types and of determinable vowels, before and after |
| ambiguity | the vowels the derivations divide, which is the price of keeping every candidate |
| audit | a sample of derivations read by hand, as [`m2-quantity.md`](m2-quantity.md) §10.1 did for the lexicon |

No figure is quoted without the artefact digest and the date, and the thresholds are settled on the
first full run rather than before it, for the reason §10 of the quantity note gives.

**Measured 2026-12-01.** The ending table kept 379 endings: the rule that an ending whose attestations
disagree is dropped is far stricter than §2 assumed, and it is what bounds the reach. The artefact holds
615 keys and 2,866 readings, sha256 `7a6abb0a36392fbcefc17f9e78a338d14c87a4707ad6fdf39fc197539945c29a`.
Of the 4,253 silent held-out types, **123** gain a reading, not the 3,354 that §2 measured as reachable,
and the derived readings are right on 14 of the 16 vowels they speak for, which is 87.5%; over the whole
corpus they are right on 135 of 182, which is 74.2%. Relaxing the ending rule, for instance by keeping
the majority pattern and marking it provisional, is the obvious next step and is not taken here.

## 10. Decisions this note takes

1. **The morphology is built into an artefact, not run at scan time.** The index is 375 MB and the
   derivation needs a lemma prefix scan per form; building once keeps the analysis path pure and makes
   the gate cheap. The same question for text outside the corpus vocabulary is already open in
   [`m2-quantity.md`](m2-quantity.md) §4 and is not settled here.
2. **The ending table is mined and committed.** It states a rule about the language, so it belongs in
   `knowledge/`, with the count behind each row; an ending whose evidence disagrees is dropped.
3. **Enclitics are the splitter's, contractions are not.** `-que`, `-ne` and `-ve` are separated before
   this module sees a token, by the module [`m2-clitics.md`](m2-clitics.md) designs; `-st` removes a
   vowel and belongs to `phonology` at M3.
4. **A derivation is provisional and never marked.** It licenses a weight at a cost; it never licenses
   a macron, because a macron is a claim about a vowel's length and a derivation is an inference from
   a paradigm.
5. **Every fitting lemma is kept.** The meter chooses at M3, and a single guessed lemma would hide the
   ambiguity the measurement is supposed to count.

