"""Divisions are enumerated, ranked, and bounded, and never depend on the printing."""

from __future__ import annotations

from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest

from autoscanner import prices
from autoscanner.orthography import KB_ROOT, OrthographyProfile, load_profile, normalise
from autoscanner.syllabify import (
    MAX_DIVISIONS,
    ClusterCut,
    Clusters,
    ClustersError,
    RulesError,
    SyllableRules,
    divisions,
    load_rules,
    roles,
    spans,
    syllables,
)
from autoscanner.text import is_foreign_letter

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
GREEK = KB_ROOT / 'orthography' / 'greek.toml'
LATIN = KB_ROOT / 'syllabify' / 'latin.toml'


@pytest.fixture(scope='module')
def profile() -> OrthographyProfile:
    """Return the classical profile.

    Returns:
        The profile the corpus is written in.
    """
    return load_profile(CLASSICAL)


@pytest.fixture(scope='module')
def greek() -> OrthographyProfile:
    """Return the Greek profile.

    Returns:
        The profile Greek script is read through.
    """
    return load_profile(GREEK)



@pytest.fixture(scope='module')
def rules() -> SyllableRules:
    """Return the Latin syllable rules.

    Returns:
        The rules mined from the corpus.
    """
    return load_rules(LATIN)


def _first(word: str, profile: OrthographyProfile, rules: SyllableRules) -> tuple[str, ...]:
    """Return the cheapest division of *word* as syllables.

    Args:
        word: The word as printed.
        profile: The orthography to read it in.
        rules: The rules in force.

    Returns:
        The syllables of the cheapest division.
    """
    lattice = divisions(normalise(word, profile), profile, rules)
    return syllables(lattice.word, lattice.divisions[0])


@pytest.mark.parametrize(
    ('word', 'expected'),
    [
        ('silva', ('sil', 'ua')),
        ('silvae', ('sil', 'uae')),
        ('patrem', ('pa', 'trem')),
        ('nocte', ('noc', 'te')),
        ('iam', ('iam',)),
        ('caelum', ('cae', 'lum')),
        ('Aenēās', ('ae', 'ne', 'as')),
        ('hujus', ('hui', 'us')),
        ('Troia', ('troi', 'a')),
        ('maior', ('mai', 'or')),
        ('peior', ('pei', 'or')),
        ('eius', ('ei', 'us')),
        ('cuius', ('cui', 'us')),
        ('huius', ('hui', 'us')),
        ('aiō', ('ai', 'o')),
    ],
)
def test_the_cheapest_division_follows_the_corpus(
    word: str, expected: tuple[str, ...], profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """The ranking puts the corpus's own reading first."""
    assert _first(word, profile, rules) == expected


@pytest.mark.parametrize(
    ('word', 'expected'),
    [
        ('biiugis', ('bi', 'iu', 'gis')),
        ('abicio', ('ab', 'i', 'ci', 'o')),
        ('conicio', ('con', 'i', 'ci', 'o')),
        ('diei', ('di', 'e', 'i')),
        ('adii', ('ad', 'i', 'i')),
        ('Gaius', ('ga', 'i', 'us')),
        ('Troius', ('tro', 'i', 'us')),
        ('Deianira', ('de', 'i', 'a', 'ni', 'ra')),
        ('Achaia', ('a', 'cha', 'i', 'a')),
        ('Darius', ('da', 'ri', 'us')),
    ],
)
def test_an_allen_exception_division_is_available(
    word: str, expected: tuple[str, ...], profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """The exception's division is in the lattice, even where the ranking puts another first."""
    lattice = divisions(normalise(word, profile), profile, rules)
    readings = ['|'.join(syllables(lattice.word, division)) for division in lattice.divisions]
    assert '|'.join(expected) in readings


def test_a_run_may_name_an_onset_the_inventory_lacks(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`squalida` begins with `squ`, which the inventory records only as the miner's `sq`."""
    assert not divisions(
        normalise('squalida', profile), profile, rules, strict_onsets=True
    ).divisions
    extended = replace(rules, onsets=rules.onsets | frozenset({'squ', 'phth'}))
    lattice = divisions(
        normalise('squalida', profile), profile, extended, strict_onsets=True
    )
    assert lattice.divisions
    assert syllables(lattice.word, lattice.divisions[0])[0].startswith('squ')


def test_a_licensed_preverb_makes_one_heavy_syllable(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`praeoptarit` may head with `praeop`, and only because a licence names the preverb."""
    plain = divisions(normalise('praeoptarit', profile), profile, rules)
    assert all('praeop' not in syllables(plain.word, d) for d in plain.divisions)
    licensed = divisions(normalise('praeoptarit', profile), profile, rules, licensed={'aeo': 4})
    readings = ['|'.join(syllables(licensed.word, d)) for d in licensed.divisions]
    assert 'praeop|ta|rit' in readings


def test_a_consonantal_u_heads_an_onset_or_follows_q_or_ng(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`u` is `/w/` only at a syllable's head, after `q`, or in the labiovelar `ngu`."""
    for word in ('suauis', 'diuum', 'sanguis', 'uir', 'quod'):
        lattice = divisions(normalise(word, profile), profile, rules)
        for division in lattice.divisions:
            cuts = set(division.cuts)
            for index, char in enumerate(lattice.word.normalised):
                if char != 'u' or division.roles[index] != 'consonant':
                    continue
                before = lattice.word.normalised[index - 1]
                labiovelar = (
                    before == 'g'
                    and index >= 2
                    and lattice.word.normalised[index - 2] == 'n'
                )
                heads = index == 0 or index in cuts or before == 'q' or labiovelar
                assert heads, f'{word} reads a consonantal u inside {division.cuts}'


def test_a_labio_velar_keeps_its_u_in_the_onset(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`pinguis` is `pin|guis` and `pinguia` is `pin|gui|a`: the `u` of `ngu` is the off-glide."""
    letter_roles = roles(normalise('pinguia', profile))
    assert letter_roles[4] == 'consonant'
    for word, expected in (('pinguis', ('pin', 'guis')), ('pinguia', ('pin', 'gui', 'a'))):
        lattice = divisions(normalise(word, profile), profile, rules)
        readings = {syllables(lattice.word, division) for division in lattice.divisions}
        assert expected in readings


def test_a_strict_run_begins_only_with_an_attested_onset(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`dj` is not an onset the corpus shows, so a strict run has no one-syllable `diuum`."""
    lax = divisions(normalise('diuum', profile), profile, rules)
    assert any(len(syllables(lax.word, d)) == 1 for d in lax.divisions)
    strict = divisions(normalise('diuum', profile), profile, rules, strict_onsets=True)
    readings = [
        (syllables(strict.word, division), division.cost) for division in strict.divisions
    ]
    assert readings
    assert all(len(parts) > 1 for parts, _ in readings)


def test_a_three_syllable_reading_is_always_available(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`siluae` carries the reading Epodes 13.2 needs, at a cost, not instead of the cheaper one."""
    lattice = divisions(normalise('siluae', profile), profile, rules)
    readings = [
        (syllables(lattice.word, division), division.cost) for division in lattice.divisions
    ]
    assert readings[0] == (('sil', 'uae'), 0)
    assert (('si', 'lu', 'ae'), 1) in readings


@pytest.mark.parametrize('spelling', ['silvae', 'siluae'])
def test_the_spelling_does_not_change_the_lattice(
    spelling: str, profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Two spellings of one word yield the same divisions, costs and order.

    The corpus prints `v` for a consonantal `u` and `j` for a consonantal `i`, and a division may
    still read the letter as a nucleus — gold divides `silvae` `si|lu|ae` at Epodes 13.2 — so the
    lattice offers both readings whatever the spelling. The printed letter settles nothing,
    including what a word begins with.
    """
    other = 'siluae' if spelling == 'silvae' else 'silvae'
    one = divisions(normalise(spelling, profile), profile, rules)
    two = divisions(normalise(other, profile), profile, rules)
    assert [(d.cuts, d.cost) for d in one.divisions] == [(d.cuts, d.cost) for d in two.divisions]


def test_a_letter_of_another_script_is_not_a_latin_letter() -> None:
    """Greek is a letter, just not one this analyser reads; punctuation is neither."""
    assert is_foreign_letter('\u03b1')
    assert is_foreign_letter('\u1f50')
    assert not is_foreign_letter('a')
    assert not is_foreign_letter('ā')
    assert not is_foreign_letter('†')
    assert not is_foreign_letter('—')


def test_greek_words_get_their_own_note(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """A Greek word is not an unscannable Latin word, and the report says which it is."""
    greek = divisions(normalise('\u03b1\u1f50\u03c4\u1f78\u03c2', profile), profile, rules)
    assert greek.notes == ('non_latin_script',)
    marks = divisions(normalise('†', profile), profile, rules)
    assert marks.notes == ('no_letters',)
    """Every syllable's span is contiguous, they run in order, and together they cover the word."""
    word = normalise('Aenēās,', profile)
    lattice = divisions(word, profile, rules)
    for division in lattice.divisions:
        pieces = spans(word, division)
        assert pieces[0][0] == 0
        assert pieces[-1][1] == 6
        for (start, end), (next_start, _) in pairwise(pieces):
            assert start < end
            assert end == next_start


def test_a_word_with_no_vowel_has_no_lattice(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Consonants alone are not a syllable, and the note says so."""
    lattice = divisions(normalise('st', profile), profile, rules)
    assert not lattice.divisions
    assert lattice.notes == ('no_nucleus',)


def test_a_word_with_no_letters_has_no_lattice(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """Punctuation alone produces the empty lattice, with a note."""
    lattice = divisions(normalise('—', profile), profile, rules)
    assert not lattice.divisions
    assert lattice.notes == ('no_letters',)


def test_the_lattice_is_bounded(profile: OrthographyProfile, rules: SyllableRules) -> None:
    """No chosen word comes near the bound, and the bound is declared."""
    for word in ('aeiouaeiouaeiou', 'siluae', 'Amphitryōniadēs'):
        lattice = divisions(normalise(word, profile), profile, rules)
        assert len(lattice.divisions) <= MAX_DIVISIONS


def test_qu_is_never_divided(profile: OrthographyProfile, rules: SyllableRules) -> None:
    """No division of a `qu` word puts a boundary inside `qu`."""
    word = normalise('quae', profile)
    lattice = divisions(word, profile, rules)
    for division in lattice.divisions:
        for cut in division.cuts:
            assert word.normalised[cut - 1 : cut + 1] != 'qu'


def test_a_greek_word_divides_as_its_transliteration(
    greek: OrthographyProfile, rules: SyllableRules
) -> None:
    """Gold divisions of Greek words are reproduced from the transliterated letters."""
    assert _first('ἄνδρα', greek, rules) == ('an', 'dra')
    assert _first('κοινὰ', greek, rules) == ('coi', 'na')
    assert _first('ψυχή', greek, rules) == ('psu', 'che')

    # Gold's division of Ἀλάτριον is morphological: it closes the first syllable with `l` and
    # puts the consonantal reading in a syllable of its own. Both are reachable; the ranking
    # prefers the other.
    lattice = divisions(normalise('Ἀλάτριον', greek), greek, rules)
    readings = [syllables(lattice.word, division) for division in lattice.divisions]
    assert ('a', 'la', 'tri', 'on') in readings
    assert readings[0] == ('a', 'latr', 'ion')


def test_the_digraph_consonant_is_one_consonant(
    greek: OrthographyProfile, profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`ph`, `th` and `ch` are one sound each (Allen p. 40), so the cheapest reading never splits a
    digraph; a division that does split one is present, at a cost."""
    digraphs = ('ph', 'th', 'ch')
    for text, which in (('philosophia', profile), ('ἐφέλκεται', greek), ('Achaea', profile)):
        lattice = divisions(normalise(text, which), which, rules)
        assert lattice.divisions
        cheapest = lattice.divisions[0]
        for cut in cheapest.cuts:
            assert lattice.word.normalised[cut - 1 : cut + 1] not in digraphs
        for division in lattice.divisions:
            if any(lattice.word.normalised[cut - 1 : cut + 1] in digraphs for cut in division.cuts):
                assert division.cost >= 1
        assert any(
            lattice.word.normalised[cut - 1 : cut + 1] in digraphs
            for division in lattice.divisions
            for cut in division.cuts
        )


def test_gold_closes_a_greek_syllable_with_the_digraph(
    greek: OrthographyProfile, rules: SyllableRules
) -> None:
    """The corpus divides ἐφ|έλ|κε|ται, which waits in the lattice behind the onset reading."""
    lattice = divisions(normalise('ἐφέλκεται', greek), greek, rules)
    readings = [
        (syllables(lattice.word, division), division.cost) for division in lattice.divisions
    ]
    assert readings[0] == (('e', 'phel', 'ce', 'tai'), 0)
    assert (('eph', 'el', 'ce', 'tai'), 1) in readings


def test_a_letter_standing_for_two_consonants_goes_left(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`x` stands for k in the coda and s in the next onset, and is never an onset itself.

    The first of its two consonants closes the syllable before (Allen p. 45), so `axis` is `ax|is`
    and the `ax` is heavy by position; gold's division `a|xis` is a spelling convention the
    orthography does not offer.
    """
    lattice = divisions(normalise('axis', profile), profile, rules)
    readings = [(syllables(lattice.word, d), d.cost) for d in lattice.divisions]
    assert readings == [(('ax', 'is'), 0)]
    assert spans(lattice.word, lattice.divisions[0]) == ((0, 2), (2, 4))
    for word in ('anxius', 'finxit', 'duxit', 'exdorsuit', 'gaza', 'Mezentius', 'Amazon'):
        found = divisions(normalise(word, profile), profile, rules)
        assert found.divisions, word
        for division in found.divisions:
            parts = syllables(found.word, division)
            assert not any(part.startswith(('x', 'z')) for part in parts[1:]), (word, parts)
    initial = divisions(normalise('Zacynthus', profile), profile, rules)
    assert any(
        syllables(initial.word, division)[0].startswith('z')
        for division in initial.divisions
    )
    """`u` and `i` before a vowel are open; everything else is settled."""
    assert roles(normalise('siluae', profile)) == (
        'consonant',
        'vowel',
        'consonant',
        'ambiguous',
        'vowel',
        'vowel',
    )
    assert roles(normalise('quae', profile)) == (
        'consonant',
        'consonant',
        'vowel',
        'vowel',
    )


def _write_rules(tmp_path: Path, body: str) -> Path:
    """Write a rules file and return its path.

    Args:
        tmp_path: The directory to write in.
        body: The TOML body.

    Returns:
        The path of the file.
    """
    path = tmp_path / 'rules.toml'
    path.write_text(body, encoding='utf-8')
    return path


def test_an_empty_rules_file_is_refused(tmp_path: Path) -> None:
    """A rules file with nothing in it is an error, not an empty rule set."""
    with pytest.raises(RulesError, match='is empty'):
        load_rules(_write_rules(tmp_path, ''))


def test_an_onset_without_letters_is_refused(tmp_path: Path) -> None:
    """An onset entry with no `letters` field is refused."""
    body = '[[onset]]\nother = "x"\n'
    with pytest.raises(RulesError, match='an onset has no'):
        load_rules(_write_rules(tmp_path, body))


def test_a_cluster_without_a_coda_is_refused(tmp_path: Path) -> None:
    """A cluster entry with no `coda` field is refused."""
    body = '[[cluster]]\nletters = "br"\n'
    with pytest.raises(RulesError, match='a cluster has no'):
        load_rules(_write_rules(tmp_path, body))


def test_a_cluster_with_a_non_integer_coda_is_refused(tmp_path: Path) -> None:
    """A cluster coda that is not an integer is refused."""
    body = '[[cluster]]\nletters = "br"\ncoda = "two"\n'
    with pytest.raises(RulesError, match='non-integer'):
        load_rules(_write_rules(tmp_path, body))


def test_a_cluster_with_no_tokens_has_no_share() -> None:
    """A cut the corpus has no tokens for has a share of zero."""
    cut = ClusterCut(letters='br', coda=2, tokens=0, uses=0)
    assert cut.share == 0.0


def test_a_cluster_the_corpus_never_uses_costs_the_maximum() -> None:
    """A cut absent from the table is priced at the maximum, not at zero."""
    clusters = Clusters(entries={})
    assert clusters.of('br', 2) is None
    assert clusters.cost('br', 2) == prices.CLUSTER_MAX_COST


def test_a_missing_cluster_artefact_is_empty(tmp_path: Path) -> None:
    """A directory with no `clusters.jsonl` is an empty table."""
    assert Clusters.load(tmp_path / 'missing').entries == {}


def test_a_cluster_artefact_is_read(tmp_path: Path) -> None:
    """A record is read, its share is computed and its cut is priced."""
    directory = tmp_path / 'clusters'
    directory.mkdir()
    (directory / 'clusters.jsonl').write_text(
        '{"letters": "br", "coda": 2, "tokens": 100, "uses": 16}\n', encoding='utf-8'
    )
    clusters = Clusters.load(directory)
    cut = clusters.of('br', 2)
    assert cut is not None
    assert cut.share == 0.16
    assert clusters.cost('br', 2) == round(prices.CLUSTER_MAX_COST * 0.84)


def test_a_malformed_cluster_record_is_refused(tmp_path: Path) -> None:
    """A record that is not an object of the right shape is refused."""
    directory = tmp_path / 'clusters'
    directory.mkdir()
    (directory / 'clusters.jsonl').write_text('{}\n', encoding='utf-8')
    with pytest.raises(ClustersError, match='is malformed'):
        Clusters.load(directory)


def test_a_repeated_cluster_cut_is_refused(tmp_path: Path) -> None:
    """Two records for the same cut are refused."""
    directory = tmp_path / 'clusters'
    directory.mkdir()
    record = '{"letters": "br", "coda": 2, "tokens": 1, "uses": 1}\n'
    (directory / 'clusters.jsonl').write_text(record + record, encoding='utf-8')
    with pytest.raises(ClustersError, match='repeats'):
        Clusters.load(directory)


def test_a_coda_the_corpus_rarely_closes_costs_more(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """A run the corpus leaves in the coda is charged by how rarely it does so."""
    clusters = Clusters(
        entries={('br', 2): ClusterCut(letters='br', coda=2, tokens=100, uses=16)}
    )
    lattice = divisions(normalise('obruimur', profile), profile, rules, clusters)
    readings = [
        (syllables(lattice.word, division), division.cost) for division in lattice.divisions
    ]
    obr = next(cost for reading, cost in readings if reading == ('obr', 'ui', 'mur'))
    assert obr > readings[0][1]


def test_a_resolution_with_no_nucleus_is_skipped(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """A resolution with no vowel contributes no division, and the nucleus reading survives."""
    lattice = divisions(normalise('iqu', profile), profile, rules)
    assert lattice.divisions


def test_mn_begins_a_syllable_and_never_closes_one(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`mn` heads `Mnesthus` as an onset, so the fallback may not leave it in a coda."""
    mnesthus = divisions(normalise('Mnesthus', profile), profile, rules)
    starts = {'|'.join(syllables(mnesthus.word, division)) for division in mnesthus.divisions}
    assert 'mnest|hus' in starts
    omnia = divisions(normalise('omnia', profile), profile, rules)
    readings = {'|'.join(syllables(omnia.word, division)) for division in omnia.divisions}
    assert 'om|ni|a' in readings
    assert 'omn|ia' not in readings


def test_an_intervocalic_consonantal_i_closes_the_syllable(
    profile: OrthographyProfile, rules: SyllableRules
) -> None:
    """`maior` and `huius` read consonantal `i` only as the geminate coda, never an onset."""
    for word in ('maior', 'huius'):
        lattice = divisions(normalise(word, profile), profile, rules)
        for division in lattice.divisions:
            if division.roles[word.index('i')] == 'consonant':
                assert 3 in division.cuts, f'{word} reads consonantal i without closing the coda'
