# M2 — the clitic splitter

**Status:** implemented 2026-12-01, from a note approved the same day by the project lead. The module is `clitics`, and it is
milestone-independent: the note sits under M2 because M2 is its first consumer, not because the module
belongs to the quantity work. Its second consumer is outside this repository, which is the reason for
the decoupling §4 describes.

## 1. What the module is for

Latin writes an enclitic as part of the word before it, so `abitusque` is one token in the text, one
key in the lexicon, and absent from every dictionary even though `abitus` is in all of them. Deciding
whether a token is a host plus a clitic is a question about segmentation, and it is prior to the
question M2's quantity work asks: a length can only be looked up once the thing to look up has been
identified.

The module answers two questions and nothing else, both of them about spelling and both prior to the
question M2's quantity work asks. Where does a clitic begin, so that the host can be looked up? And
where has a contraction hidden a word, so that a text can be restored to the words that were meant?
It computes no lengths, weights nothing, and decides no meter.

Two consumers want the answer. The morphology needs the host in order to derive a length for it, and a
masking tool outside this repository needs the segmentation so that the clitic can be separated from
the word it is attached to, and needs `-st` restored to `est` because prodelision removes the copula's
vowel and leaves the host's final vowel visible. The module states both, because they are the same kind
of decision and a consumer that rewrites text wants them from one place.

## 2. What the index contains, measured 2026-12-01

Every figure here was taken against the Wiktionary index at `~/.local/share/wikt/index.sqlite`
(2,770,939 forms over 849,856 lemmas) and the corpus artefact whose `gold.jsonl` digests to
`5b443da823ef4bb7`, with the lexicon artefact whose `lexicon.jsonl` digests to `27c16aa9…`.

**The silent stratum is mostly enclitic.** Of the 29,298 held-out types, 4,253 have no lexicon
reading. 2,438 of them end in `que`, 101 in `ne` and 87 in `ue`, and of those 2,151, 82 and 75 leave a
host the lexicon already answers for. So the majority of what looks like lexical ignorance is a
tokenisation artefact: the lexicon knows the host and the clitic, and the merged key defeats the
lookup.

**The hazard is `-ne`, not `-que`.** Counting the index's own lemmas:

| clitic | lemmas ending in it | … whose host is also an indexed form | silent types ending in it | … that are themselves lemmas |
|---|---|---|---|---|
| `-que` | 266 | 90 | 2,438 | 0 |
| `-ne` | 3,251 | 2,303 | 101 | 0 |
| `-ve` (written `ue` once normalised) | 503 | 205 | 87 | 0 |

The `-ne` column is the one that matters. `disquisitione`, `absorptione`, `suffragatione` and
`inundatione` all end in `ne` and all have a host the index knows, because they are ablatives of
`-tio` nouns and the ablative singular ends in the same two letters as the interrogative particle. A
splitter that asks only whether the host exists would split every ablative in the corpus. `-que` and
`-ve` are milder but the same shape: `statue` and `datiue` are forms in their own right, and
`uterque`, `utrique` and `quodque` are lemmas whose `que` is not an enclitic for any purpose this
project cares about.

**The corpus cannot supply the negative examples.** Gold divides `usque` as `us|que` and `abitusque`
as `a|bi|tus|que`, so a syllabification says nothing about whether the `que` is a clitic. What the
corpus does supply is the token inventory of 99,318 keys, which is evidence about what an editor
considered one word, and the 2,151 silent types whose host the lexicon knows, which is a positive set
the splitter must recover.

**What is not a clitic, and why the module states it anyway.** `-st` is not a clitic, because `damnast`
is `damna est` with the vowel of `est` lost: it removes a letter rather than adding a syllable. Allen
calls the phenomenon prodelision, or aphaeresis, and states its environment in the supplementary note to
pp. 78 f.: a final vowel followed by the copula `est` or `es`, where the initial `e` is eliminated, with
the same applying to the nasalised vowels of final `-m`, and the same phenomenon at the junction of
final `s` with `est` in early Latin and in inscriptions. His examples are `sub imost` (Aen. xi 23),
`tumulost`, `probatumst` (Lucr. ii 94), `Romanust` (Geo. iii 148), `molestust`, `Interemptust` and
`uocitatust`.

219 of the 4,253 silent held-out types end in `st`, so the phenomenon is not rare in this corpus
either. The module restores the copula because a consumer that rewrites text needs the word back, and
because the host's final vowel is the thing prodelision leaves visible and the thing a length has to be
found for. It does not decide what the restored `est` does to the metre; that is `phonology`'s at M3.

## 3. Scope

In scope: the enclitics `-que`, `-ne` and `-ve`, and the general shape of a host plus a clitic, so that
a further clitic is a row in a table rather than a change to the code. Also in scope: the restoration
of prodelided `est`, as a separate operation with the same evidence and the same ranking, because the
second consumer rewrites text and needs the copula back.

Recorded but not built: prodelided `es`, which Allen's note to pp. 78 f. puts alongside `est` and which
the same machinery would cover; `-ce` (`hunc`, `illuc`), `-met` (`egomet`), `-pte` (`suopte`), and the
`-dam`/`-dem`/`-dum` set (`quidam`, `idem`, `nondum`). Each is a genuine clitic and each collides with
ordinary inflections in the same way `-ne` does, so each needs the same measurement before it is added;
none of them appears often enough in this corpus to pay for itself now.

Out of scope: elision, which removes a final vowel across a word boundary and belongs to `phonology` at
M3; synizesis, which changes nuclei inside a word rather than splitting one; and any decision about
what a restored word does to the metre.

## 4. Interface

The module is `clitics`. It imports nothing from `model`, `corpus`, `quantity`, `orthography` or
`syllabify`: it takes a token and a lookup interface, and returns analyses. That import list is the
point of the module, because the second consumer is a different project and should not have to depend
on a corpus reader and an artefact model to find out where a clitic starts or what a contraction hid.

```python
@dataclass(frozen=True, slots=True)
class Clitic:
    """One enclitic, as the knowledge base states it."""
    text: str                  # normalised: 'que', 'ne', 'ue'
    written: str               # as printed: 'que', 'ne', 've'
    slot: str                  # 'enclitic', with the particle's name: coordinating, interrogative
    pos: frozenset[str]        # parts of speech it attaches to; empty means any
    lengths: tuple[str, ...]   # its own vowel lengths as text, read by a consumer that needs them
    source: str                # the citation for its length and its behaviour

@dataclass(frozen=True, slots=True)
class Evidence(StrEnum):
    """What makes one reading of a token better than another."""
    ATTESTED_WHOLE = 'attested-whole'      # the token itself is a form or lemma in the index
    HOST_FORM = 'host-form'                # the host is an indexed form
    HOST_LEMMA = 'host-lemma'              # the host is an indexed lemma only
    HOST_DERIVED = 'host-derived'          # the host is neither, but the morphology derives it

class Kind(StrEnum):
    """Which spelling phenomenon an analysis reports."""
    ENCLITIC = 'enclitic'
    PRODELISION = 'prodelision'

@dataclass(frozen=True, slots=True)
class Analysis:
    """One reading of a token as more than one word, with what supports it."""
    kind: Kind
    words: tuple[str, ...]     # the words the token becomes, in order: ('abitus', 'que')
    host_end: int              # offset where the clitic or the contraction begins in the token
    clitic: Clitic | None      # the enclitic, or None when the copula was restored
    evidence: Evidence
    rank: int                  # 0 is the best-supported reading of this token

class Index(Protocol):
    """What the splitter needs to know about the language."""
    def is_form(self, key: str) -> bool: ...
    def is_lemma(self, key: str) -> bool: ...
    def pos_of(self, key: str) -> frozenset[str]: ...

def load_clitics(path: Path) -> tuple[Clitic, ...]: ...

def analyse(token: str, index: Index) -> tuple[Analysis, ...]: ...

def split(token: str, index: Index) -> tuple[Analysis, ...]: ...

def restore(token: str, index: Index) -> tuple[Analysis, ...]: ...
```

`analyse` returns every reading it can support, best first. `split` and `restore` are the same function
filtered to one `Kind`, so a consumer that wants both calls `analyse` once and a consumer that wants one
calls the one it wants. An empty tuple means the module found nothing, and never means the token is
wrong.

`words` is what a consumer writes out, and `host_end` is the offset at which the clitic or the
contraction begins in the token as given, so that a consumer can rewrite the token knowing which part
of it was the host and which part was not. Two cases make the offset worth carrying. `damnast` has a
host of five letters and `words` of `('damna', 'est')`, so the restored text is longer than the token
and a consumer that rewrote by length alone would drift. `Interemptust` has a host of ten visible
letters but a restored host of eleven, because the `s` the host ended in is not written in the token;
`host_end` says where the host's written part stops and `words[0]` says what the host is, and neither
alone is enough.

The knowledge file is `knowledge/clitics/latin.toml`, committed. Each entry carries the clitic's text
in both spellings, the parts of speech it attaches to, its own vowel lengths as text, and the citation
for its behaviour. The lengths are text and not `quantity.Length` so that this module stays free of
the analysis path; a consumer that needs a length converts it, and one that does not never sees it.

The index is the interface, not the artefact. The quantity artefact is restricted to the corpus
vocabulary and normalised to a canonical key, which is exactly what a splitter must not rely on: it needs
the index's 849,856 lemmas, its 2,770,939 forms and their parts of speech. An implementation may back
`Index` with a SQLite connection, with an in-memory set, or with a derived table built once; the module
does not care which.

**What the module deliberately does not do**, because a consumer already has it and would only have to
undo it: it does not tokenise a text, it does not touch punctuation or capitalisation, and it does not
build a string. It is handed a token and returns words. A consumer that rewrites running text keeps its
own tokeniser and its own punctuation handling, calls the module per token, and joins the words with
whatever separator it uses. A consumer that only wants to know where a clitic begins reads `host_end`
and never looks at `words`.

That shape is also what makes a hand-maintained stop list unnecessary. A list of words that must not be
split is a stand-in for the question "is this token already a word", and the index answers that
question directly and over its whole vocabulary, so a consumer holding such a list can drop it where an
`Index` is available and keep it only as the fallback for when one is not.

## 5. Invariants

1. **An attested token is never split at rank 0.** If the whole token is an indexed form or lemma, the
   unsplit reading ranks above every split, which is what keeps `usque`, `ave`, `statue`,
   `disquisitione` and `uterque` whole. The split may still be offered below it, because `ave` can be
   `a` plus `-ve` in a text where the greeting is not meant, and the meter is the thing that decides.
2. **A split needs a host.** No analysis is offered unless the host is an indexed form, an indexed
   lemma, or a form the caller's derivation supplies. A split with no host is a guess about spelling.
3. **Every analysis names its evidence.** The `Evidence` value is part of the answer, so a caller can
   require a standard and a trace can say what supported a decision.
4. **No length, no weight, no meter.** The module states where a clitic begins and ends and what a
   contraction hid. It never computes a syllable, a length or a weight, and it never reads a corpus
   weight.
5. **Restoration adds the copula and never removes a letter from the host.** `damnast` becomes `damna`
   and `est`, and the host is returned exactly as it was printed, because prodelision leaves the host's
   final vowel visible and that vowel is the thing a length is looked for.
6. **Restoration needs the prodelision environment.** The host ends in a vowel or in `m`, or in `s` at
   the junction Allen records as `-us + est → -ust`, where the written form keeps the `s` of the copula
   and loses the host's. A token ending in `st` whose host fits none of those is not a prodelision.

7. **Ambiguity is kept.** Two hosts that both fit are two analyses, ranked, not one guess.
8. **Determinism and purity.** The same token and index give the same analyses in the same order, and
   the module holds no mutable state.
9. **The knowledge is a table, not code.** Adding a clitic is adding a row with its citation; a clitic
   that needs a rule the table cannot express is a sign the table's shape is wrong.

## 6. Algorithm

**Match the clitic.** The token is normalised with the same normalisation the rest of the project uses, and each
clitic in the table is tested against it, longest text first so that a longer clitic wins over a
shorter one that is its suffix. A token shorter than the clitic plus two letters is not considered,
since a one-letter host is not a host.

**Rank the readings.** The whole token is tested against the index first: if it is a form or a lemma,
`ATTESTED_WHOLE` is rank 0 and every split is ranked below it. Otherwise each candidate host is tested
in order — indexed form, then indexed lemma, then the caller's derivation — and the first that succeeds
gives the split its evidence. Parts of speech narrow the candidates where the table states them: an
interrogative `-ne` on a noun is not the same proposition as `-ne` on a verb, and a clitic whose table
entry names the parts of speech it attaches to only matches a host of one of those parts.

**Restore the copula.** A token that ends in `st` is offered as a prodelision when a host can be found
for it, and the host is found in one of two ways. When the remainder ends in a vowel or in `m` the host
is the remainder itself, which covers `damnast` (`damna`), `tumulost` (`tumulo`) and `probatumst`
(`probatum`). When the token's last three letters are `ust` the host is the remainder plus `s`, which is
the junction Allen writes as `-us + est → -ust` and which covers `Interemptust` (`Interemptus`),
`molestust` and `Romanust`; the `s` written in the token belongs to the copula there, not to the host.

Either way `words` is the host and `est`, `host_end` is the offset at which the written remnant of the
contraction begins, and `clitic` is None. The whole token is tested against the index first, so `est`
and `post` stay whole, and the candidate host must be attested, so `amorst` offers nothing. The copula
is restored as `est` in full, because prodelision removed a letter rather than adding a syllable and the
consumer wants the word back.

**Stop there.** The module does not attempt to decide between two readings that the evidence ranks
equally, and it does not consult the meter, the clause or the line. Those are the decoder's business at
M3, and a splitter that guessed would take the choice away from it.

## 7. Failure modes

| condition | outcome |
|---|---|
| the token does not end in a clitic in the table | empty result |
| the token is shorter than the clitic plus two letters | empty result |
| the whole token is an indexed form or lemma | `ATTESTED_WHOLE` at rank 0, splits below it |
| the host is an indexed form | `HOST_FORM`, ranked below any attested whole token |
| the host is only a lemma | `HOST_LEMMA`, ranked below a form |
| the host is neither and the caller supplies no derivation | the split is not offered |
| two clitics match the same token | the longer is offered first, and both are returned |
| the token ends in `st` and a host can be found | `PRODELISION`, `words` of the host and `est` |
| the host is the remainder, ending in a vowel or `m` | the host as written, `host_end` at the start of `st` |
| the token ends in `ust` and the remainder plus `s` is attested | the host carries an `s` the token does not show |
| the token ends in `st` and no host fits | no prodelision offered |
| the token is itself attested (`est`, `post`) | `ATTESTED_WHOLE` at rank 0, restoration below it |
| the index is unavailable | the module raises rather than guessing, and the caller decides what to do |

## 8. Test plan

Unit tests, one per rule, on a toy index:

- **the guard**: `usque`, `ave`, `statue` and `disquisitione` are attested whole and are not split at
  rank 0, and the `ave` case still offers `a` + `-ve` below it;
- **the split**: `abitusque` yields `abitus` + `que` at rank 0 with `HOST_FORM`; `acamasque` yields
  `acamas` + `que` with `HOST_LEMMA` when the host is only a lemma;
- **the ablative**: `disquisitione` yields no split at rank 0 when it is attested, and yields
  `disquisitio` + `ne` only below rank 0;
- **`-ne` and `-ve`**: an interrogative and a coordinating particle are returned where the text has
  them, and the table's spelling is `ve` where the text prints `ue`;
- **the short host**: `aeque` yields nothing when the host `ae` is shorter than two letters;
- **the longest match**: a token ending in two clitics returns the longer first;
- **no length**: the return value carries no length, weight or syllable;
- **purity**: the same token and index give the same result twice;
- **prodelision**: `damnast` yields `('damna', 'est')` at rank 0 with `host_end` of five; `tumulost` and
  `probatumst` likewise restore a host ending in a vowel and in `m`; and `Interemptust`, `molestust` and
  `Romanust` restore a host ending in `s`, which the token does not show, so `words[0]` is one letter
  longer than the visible host;
- **not prodelision**: `est`, `post` and `ast` are attested whole and stay whole; `amorst` yields
  nothing, because its host fits no junction Allen records;
- **the offset**: `damnast`'s `host_end` is five while the token is seven letters and the two restored
  words total eight, so a consumer rewriting by length alone would be wrong and one using `host_end` is
  not.

The measurements are over the index and the corpus, not fixtures:

- **the false-positive suite**: every clitic-confusable lemma — one whose key ends in the letters of a
  clitic, such as `usque` or `disquisitione` — is passed to `split` and must not
  be split at rank 0. The population is 266 for `-que`, 3,251 for `-ne` and 503 for `-ve`, and the
  suite is the check that the guard does what §2 says it must;
- **the positive set**: the 2,151 held-out silent types whose host the lexicon answers for must each be
  split at rank 0, which is the check that the guard does not throw the baby out;
- **a hand-checked sample**: 100 tokens drawn from the corpus vocabulary, read by hand, and recorded
  with the run that reports them.

## 9. Gate

The module's gate is the two suites in §8, reported as counts rather than percentages, together with the
effect on M2's own figures: the silent share of held-out types and vowels with the splitter in place,
and the accuracy of the readings the host supplies. No figure is quoted without the index's digest and
the date.

**Measured 2026-12-01** against the index whose digest is `de1de414556db4ab4867246b96ece4daf79020fccd60a4abce37c5fda99b91e3`:
of 3,857 clitic-confusable lemma keys, **none** is split at rank 0, so the guard costs nothing where the
index has already decided; and of the 4,130 held-out types that no dictionary reading covers, **2,429**
are split at rank 0, which is 58.8% of the silence. The hand-checked sample of §8 has not been taken.

## 10. Decisions this note takes

1. **The splitter is its own module with no analysis dependencies.** It imports nothing from the
   corpus, the model, the orthography or the quantity code, so that a second project can depend on it.
2. **An attested token is never split at rank 0, but may be split below it.** The guard against
   `usque`, `ave` and `disquisitione` is a ranking rather than a veto, because `ave` is genuinely two
   words in some texts and the meter decides.
3. **The index is the interface, not the artefact.** The corpus-restricted, normalised lexicon is the wrong
   input for a question about spelling and lemma identity.
4. **The clitic's own quantity lives in the table as text.** The module states it so that a consumer
   needs no second source, and types it as text so that this module owes nothing to `quantity`.
5. **Prodelision is a restoration, not a clitic, and the module states it anyway.** `-st` removes a
   letter and a clitic adds one, so they are different phenomena with the same shape; the second
   consumer rewrites text and needs the copula back, so `restore` returns it and `split` does not. The
   autoscanner analysis path ignores it, because what a restored `est` does to the metre is
   `phonology`'s at M3.
6. **The table starts with three clitics.** `-ce`, `-met`, `-pte` and the `-dam`/`-dem`/`-dum` set are
   recorded for the same treatment when a consumer needs them.
7. **The module returns words, never text.** It does not tokenise, does not touch punctuation, and does
   not build a string, so a consumer keeps the text handling it already has and the module stays usable
   from a pipeline that knows nothing about this repository.

