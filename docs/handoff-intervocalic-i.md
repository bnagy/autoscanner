# Handoff: the intervocalic `i` rule

## State

The rule is implemented in the shared syllabifier and covered by 52 passing tests, but the Aeneid
scan is not yet correct and is well below its baseline: `line ~ gold` is 9,363 against 9,819 before
the rule, and the gap report is 541 lines against 80. The specific failing line is 1.733, where
`hujus` scans `huj|us` with the first syllable light and gold has `hu|jus` with `hu` heavy. The
syllable count is right; the weight is not.

## The rule and its source

The local Allen is `books/vox-latina-allen-2004.pdf`. The printed pages 38-39 are PDF pages 53-54,
because the PDF is offset by fifteen pages and the printed number is on the last line of each page.
Those pages state that a single intervocalic consonantal `i` stands for double consonantal `i`, so
the preceding syllable is heavy by position (`reicit` stands for `reiiicit`; `maior` derives from
`mag-ids`), and that the spelling keeps one `i`. The exceptions are the compounds whose second
element begins with the consonantal `i` (`biiugus`, `quadriiugus`, and the long-vowel
`diiudico`/`traiectus` set), the compounds of `iacio` (`conicio` stands for `coniicio`, first
syllable heavy), and the vocalic `i` of `Gaius`, `Deianira` and `Achaea`. The working note adds the
endings `-ēī`, `-āī` and `-iī` and the names `Trōius` and `Dārīus`; `Aenēās` has no `i` and cannot
illustrate the class. `pdftotext` and `pdfinfo` are not installed, so the pages were read with
PDFKit through `osascript -l JavaScript`.

## What is implemented

- `src/autoscanner/syllabify.py`: `roles` marks the intervocalic `i`; `_intervocalic_i_role`
  returns the double (`consonant`), the single `i` of `iugum` (`single`) or the vocalic `i`
  (`vocalic`). `divisions` computes `single_positions`, `no_join` and `closed`;
  `_boundary_choices` and `_boundary_options` take `single` and `closed`; `_groupings` takes
  `no_join`.
- `knowledge/syllabify/latin.toml`: `[[cluster]] letters = "i" coda = 1 also = 0`, with the
  Allen pp. 38-39 source.
- `tests/test_syllabify.py`: eight core cases (`hujus`, `Troia`, `maior`, `peior`, `eius`,
  `cuius`, `huius`, `aiō`) in the cheapest-division table, and seven exception cases checked as
  available in the lattice (`biiugis`, `abicio`, `conicio`, `diei`, `adii`, `Gaius`, `Troius`).
- `docs/design/m1-orthography-syllabification.md`: a paragraph stating the rule, the option in the
  lattice, and the three exceptions.

## The blocker

1.733 is `esse velis, nostrosque hujus meminisse minores.` The record gives `hujus | huj|us | w S`;
  gold is `hu|jus | S S`. The `i` in the coda is counting as one consonant, so `huj` is light. The
  letters `x` and `z` are the precedent for a letter that stands for two consonants: they are
  `[[cluster]]` entries with `coda = 1` and `also = 0`, and the syllable before them is closed. The
  `i` entry has the same shape, but the position/quantity layer does not treat the written `i` as
  the first half of a geminate whose second half heads the next syllable. The next change is in
  that layer, with a test that `hu|jus` weighs `S S`.

## The regression

The scan is 9,363 `line ~ gold` and 541 report gaps; the page shows 544. The baseline before the
rule is 9,819 and 80. The rule over-fires in three places: the forced consonantal reading changes
words where gold has a vocalic `i`; the `vocalic` ending and name branches are general; and the
`closed` `iacio` option applies to the listed stems but the ranking still differs. The rule must
return to at least the 9,819/80 baseline before it can stand. As an option in the lattice the `i`
stays `ambiguous` and the scan measured 9,517/380; as a forced reading it measured 9,363/541.
Neither is acceptable.

## Next steps

1. Fix the coda `i` weight in the position/quantity layer, following `x` and `z`, and add the
   1.733 `hujus` test.
2. Narrow the exception branches to the stated words and re-measure against 9,819/80; check
   `Troia` and the `hujus`/`huius` lines.
3. Regenerate the report and the page; the page server is `spike/gap_review.py` on port 8765.
4. Run the five gates; the suite excluding the corpus lock passes.
5. Record the decision in an ADR: the rule as a stated reading or an option, the price of the
   exception, and the separate treatment of the 1.698 `aurea` synizesis (a grammar quantity plus a
   join, not a quantity flip).
6. The two Aeneid corpus-lock entries await a deliberate relock. The 1.629 `voluit`/`volvit` is a
   lemma difference the lead will mark, and the mark sidecar is the lead's; it is currently empty.

## Commands

```
/Users/ben/venv/py314/bin/python spike/scan_aeneid.py
/Users/ben/venv/py314/bin/python spike/mismatches.py --kind gold --limit 1000
/Users/ben/venv/py314/bin/python -m pytest tests/test_syllabify.py -q
/Users/ben/venv/py314/bin/python -m pytest -q --ignore=tests/test_corpus_regression.py
ruff check .
mypy
/Users/ben/venv/py314/bin/pydoclint src
/Users/ben/venv/py314/bin/lint-imports
```

## Files

The changed files are the four above. The regenerated artefacts are
`artefacts/aeneid-scan.jsonl`, its metadata, and `artefacts/aeneid-gaps.txt`; the page serves the
current scan. The case table `artefacts/case-aeneid` exists, but the hexameter scanner does not
read it: the grammar and UDPipe work is a separate change.
