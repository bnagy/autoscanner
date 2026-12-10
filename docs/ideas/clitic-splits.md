# An unknown token ending in `-ne` is split whether or not it carries an enclitic

**Observed:** 2026-12-02, from the run recorded in `artefacts/aeneid-scan.jsonl`.

## The problem

A token that the lexicon does not hold is offered to the splitter in `src/autoscanner/clitics.py`,
which finds the best-supported reading of it as a host plus one of `-que`, `-ne` or `-ve`. Whatever
that reading is, it is accepted, and the token is then scanned as the two words it proposes. Nothing
asks whether the token might simply be a word of its own that happens to end in one of those letters,
so a name or a rare form is read as a host with an enclitic attached to it.

Three instances are visible in that run, and all three are wrong:

| token | recorded split | the truth |
|---|---|---|
| `Īlionē` (1.653) | `ilio` + `ne` | a Greek name with no enclitic in it |
| `Tiberīne,` (6.873, 7.797) | `tiberi` + `ne` | the vocative of `Tiberīnus` |
| `Chāone` (3.335) | `chao` + `ne` | the ablative of `Chāon` |

`Īlionē` is the awkward one, because the line it appears in now agrees with gold where it did not
before: the false split happens to give the word four syllables against gold's four, so the line
joined the twelve that the clitic work repaired. An improvement that arrives by the wrong route is
still a false claim in the record, and the record is what downstream work will read.

The damage is not confined to the marks. The artefact now asserts, for 52 occurrences, that the token
is a host with an enclitic, and four of those occurrences, over three distinct forms, are false.
Anything that consumes the `clitic` field to phonetify a token or to attribute a form to a lemma
inherits the error.

## Why it happens

The splitter ranks its analyses by the evidence for the host: a host that is an attested form ranks
above one that is only a lemma. It does not have an opinion about whether the enclitic belongs there,
and neither does the reader. The one check that could refuse the split is the counts artefact, which
states how the corpus uses a form, and `_split` consults the lexicon for the host but not the counts
for the token or the host.

## Options

1. **Refuse the split when the counts artefact holds the token.** This is the cheapest and the most
   conservative: a token the corpus knows as a word is a word. It would not catch any of the three
   above, because none of them is in the counts artefact either, so it is worth having and not
   sufficient on its own.
2. **Refuse the split unless the host is attested with that enclitic.** The corpus's own divisions
   would say whether `Tiberī` ever takes a `-ne`, and the names artefact records a division for every
   form it holds. This tests the proposal against usage rather than against morphology, and it is the
   option most likely to be right about names, which is where the errors are.
3. **Prefer a whole-token reading whenever the morphology can produce one.** The morphology artefact
   already exists for the M2 gate and can inflect a form the lexicon lacks. A split would then be
   reserved for tokens no inflection explains, which is what an enclitic is.
4. **Charge a price for splitting.** A split that is licensed only by letters would lose to any
   competing reading. This is the least attractive, because the price would have to be tuned against
   the very thing it is meant to decide.

## What would settle it

A count of the tokens in the corpus whose last two letters are `ne`, `ue` or `que` and which gold
divides as one word, split by whether the corpus agrees with the corpus's own division. That
measurement is available from the gold artefact without new scanning, since gold's divisions are
already there. It would give the size of the false-positive population and the shape of the rule that
would exclude it.

## What done looks like

`_split` refuses a split it cannot support with evidence about the enclitic rather than evidence
about the host alone, the three tokens above are scanned as the single words they are, and a
measurement says how many splits the new rule refuses and how many of those gold agrees with.