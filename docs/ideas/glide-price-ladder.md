# The glide prices were never put through the ladder that set the count price

**Observed:** 2026-12-02, from `spike/hexameter.py` and the figures in
[`../design/m3-counts.md`](../design/m3-counts.md).

## The problem

Three prices decide whether an ambiguous `u` or `i` is a vowel or a consonant: an onset glide costs
nothing, an interior `u` costs two, and an interior `i` costs two. Every one of them was chosen by
judgement. The price on a contradicted syllable count, by contrast, was chosen by running a ladder:
the scanner ran at ten, twenty, forty and eighty over the whole Aeneid and the agreement at each step
said where the gain stopped. The count price is therefore forty because 9,674 lines at ten, 9,745 at
twenty, 9,746 at forty and 9,746 at eighty is a curve that has flattened, and the glide prices have no
such curve behind them.

That gap matters more than it looks, because the glide price is what stops the scanner shrinking a
line when the template would admit thirteen syllables as readily as seventeen. Book 1 moves from
57.80% to 83.33% of lines on the price of one glide, and a single consonant price moved 63 lines in
one book, so the price is decisive on close calls rather than incidental.

## Why it has not been done

Each run of the Aeneid takes about 35 seconds and the ladder needs four, so the cost is not the
obstacle. What was missing was the record of which prices produced which artefact, and that now
exists: a run writes `artefacts/aeneid-scan.meta.json` beside its records with all twelve prices, so
two runs can be compared without guessing what differed.

## Options

1. **Run the ladder over the whole Aeneid at two, four, eight and sixteen, for each of the three
   glide prices in turn.** This is the same procedure that set the count price, and it answers the
   question the same way. It is twelve runs, or four if the three prices move together.
2. **Run it per book first.** Book 1 alone is 90 lines of change in one price, so a per-book ladder
   would find the shape much faster and would show whether the price is stable across books.
3. **Model the choice instead of pricing it.** The corpus's own divisions say which `u` and `i` are
   consonants in every form the artefacts hold, so a per-form probability could replace the flat
   price where evidence exists. This is a larger change and would leave the flat price for the forms
   the artefacts do not hold, which is exactly the population that produced the current errors.

## What was tried

Option 3 above was built on 2026-12-13: `spike/mine_roles.py` counts how often the spelling prints
each `i` or `u` as a consonant at the head of a word and inside it, and `autoscanner.roles` turns
the share into a price on the same curve as the pair table. With the table loaded, the Epodes lose
four lines of gold agreement (336 to 332) and the Aeneid forty-nine (9,799 to 9,750), while Seneca's
`ia6g` gains nine (1,431 to 1,440); pricing only the consonantal role loses the Epodes one and the
senarii six. The table is therefore off by default and available with `--roles`.

A retry that read the role from the gold division instead of the spelling did not produce a usable
table: the division gives syllable boundaries, not the role, because a consonantal `u` or `i` can
share the syllable of the vowel after it. The spelling is reliable — the corpus prints `j` and `v`
for the consonant at the head of a word, inside it and in names (`Juppiter`, `Jovis`, `Venus`), and
the only `I` before a vowel is a Greek name or `iit` — so the failure is in the price, not the
evidence.

The price was then conditioned on the live choice and put through a ladder. Counted only where the
division leaves the role open, a pair joined inside one heavy syllable, the corpus is consonantal
9865 times against 50 for a word-initial `i`, 4296 against 366 inside for `i`, and 34708 against 0
and 27737 against 3368 for `u`. With the role priced only where the pair is joined, a ceiling of
four gives the Epodes 334 lines of agreement, the Aeneid 9,710 and Seneca 1,387; a ceiling of eight
gives the Epodes 336, the Aeneid 9,710 and Seneca 1,390. The flat amounts remain better on every
corpus, so the scanner keeps them and the table stays behind `--roles`. What would settle it now is
not another share: the flat prices are fitted to the decision and a corpus frequency is not.

## What would settle it

A table of agreement against price, one column per glide price, on held-out lines. The lines used to
choose the price should not be the lines used to report it, for the reason the counts artefact is
mined on a training split and measured on the works it excludes.

## What done looks like

Each glide price is set by a ladder that stops improving, the ladder is recorded in the design note
that owns the decoder, and the artefact metadata says which rung of it the current run used.