"""The lexicon is measured only where gold can be read for the vowel, and on nothing else."""

from __future__ import annotations

from autoscanner.evaluate import measure_quantity, strip_macra
from autoscanner.model import Feature, Line, Segment, Syllable, Weight, Word
from autoscanner.orthography import KB_ROOT, OrthographyProfiles, load_profile
from autoscanner.quantity import (
    Length,
    Lexicon,
    PositionRules,
    Reading,
    load_position_rules,
)

CLASSICAL = KB_ROOT / 'orthography' / 'classical.toml'
GREEK = KB_ROOT / 'orthography' / 'greek.toml'
POSITION = KB_ROOT / 'quantity' / 'position.toml'


def _profiles() -> OrthographyProfiles:
    """Return the two profiles a document is read through.

    Returns:
        The Latin and Greek profiles.
    """
    return OrthographyProfiles(
        latin=load_profile(CLASSICAL), greek=load_profile(GREEK)
    )


def _line(
    words: tuple[tuple[str, tuple[tuple[str, Weight], ...]], ...],
) -> Line:
    """Return a line built from words and their syllables.

    Args:
        words: Each word's text and its syllables with their weights.

    Returns:
        The line.
    """
    built = tuple(
        Word(
            text=text,
            syllables=tuple(Syllable(text=part, weight=weight) for part, weight in parts),
        )
        for text, parts in words
    )
    return Line(
        index=0, number='1', meter='hexameter', segments=(Segment(speaker='', words=built),)
    )


def _lexicon(*readings: tuple[Length, ...], key: str = 'rosa') -> Lexicon:
    """Return a lexicon that holds the given readings for *key*.

    Args:
        *readings: One tuple of lengths per reading.
        key: The key to hold them under.

    Returns:
        The lexicon.
    """
    return Lexicon(
        {
            key: tuple(
                Reading(lemma='test', pos='noun', tags=(), lengths=lengths)
                for lengths in readings
            )
        }
    )


def _rules() -> PositionRules:
    """Return the position rules as committed.

    Returns:
        The rules Allen states.
    """
    return load_position_rules(POSITION)



def test_an_open_non_final_syllable_is_scored_against_the_lexicon() -> None:
    """`ro|sa` is open and not final, so a heavy reading means a long vowel."""
    line = _line((('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),))
    right = measure_quantity([line], _profiles(), _lexicon((Length.LONG, Length.SHORT)), _rules())
    wrong = measure_quantity([line], _profiles(), _lexicon((Length.SHORT, Length.SHORT)), _rules())
    assert right.determinable == 1
    assert right.correct == 1
    assert right.accuracy == 1.0
    assert wrong.wrong == 1
    assert wrong.accuracy == 0.0


def test_a_closed_or_final_syllable_yields_no_evidence() -> None:
    """`pat|ris` is heavy whatever the vowel, and the line's last syllable is the meter's."""
    closed = _line((('patris', (('pat', Weight.LONG), ('ris', Weight.LONG))),))
    last = _line((('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),))
    assert measure_quantity([closed], _profiles(), _lexicon(), _rules()).determinable == 0
    assert measure_quantity([last], _profiles(), _lexicon(), _rules()).determinable == 1


def test_a_licence_mark_removes_a_syllable_from_the_measurement() -> None:
    """A syllable whose weight a licence explains says nothing about its vowel."""
    word = Word(
        text='rosa',
        syllables=(
            Syllable(text='ro', weight=Weight.LONG, features=(Feature.DIASTOLE,)),
            Syllable(text='sa', weight=Weight.LONG),
        ),
    )
    line = Line(
        index=0,
        number='1',
        meter='hexameter',
        segments=(Segment(speaker='', words=(word,)),),
    )
    assert measure_quantity([line], _profiles(), _lexicon(), _rules()).determinable == 0


def test_silence_and_disagreement_are_counted_apart() -> None:
    """No reading is silence; two readings that differ are division, not error."""
    line = _line((('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),))
    silent = measure_quantity([line], _profiles(), Lexicon.empty(), _rules())
    assert silent.silent == 1
    assert silent.accuracy == 0.0
    split = measure_quantity(
        [line],
        _profiles(),
        _lexicon((Length.LONG, Length.SHORT), (Length.SHORT, Length.SHORT)),
        _rules(),
    )
    assert split.divided == 1


def test_the_ranked_source_settles_a_disagreement() -> None:
    """The ranking source decides rather than counting as division, whichever source that is."""
    line = _line((('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),))
    lexicon = Lexicon(
        {
            'rosa': (
                Reading(
                    lemma='rosa',
                    pos='noun',
                    tags=(),
                    lengths=(Length.LONG, Length.SHORT),
                    source='lewis-short',
                ),
                Reading(
                    lemma='rosa',
                    pos='noun',
                    tags=(),
                    lengths=(Length.SHORT, Length.SHORT),
                    source='wiktionary',
                ),
            )
        }
    )
    report = measure_quantity([line], _profiles(), lexicon, _rules())
    assert report.divided == 0
    assert report.wrong == 1


def test_a_diphthong_is_not_scored() -> None:
    """A diphthong is long by nature, so no lexicon is asked about it."""
    line = _line((('rauco', (('rau', Weight.LONG), ('co', Weight.LONG))),))
    assert measure_quantity([line], _profiles(), _lexicon(), _rules()).determinable == 0


def test_the_hit_rate_counts_tokens_and_types() -> None:
    """A key with a reading is a hit, counted once as a type and once per occurrence."""
    line = _line(
        (
            ('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),
            ('rosa', (('ro', Weight.LONG), ('sa', Weight.LONG))),
        )
    )
    report = measure_quantity([line], _profiles(), _lexicon((Length.LONG, Length.SHORT)), _rules())
    assert report.words == 2
    assert report.types == 1
    assert report.hit_rate == 1.0
    assert report.type_hit_rate == 1.0
    assert report.as_dict()['determinable'] == 3


def test_the_ablation_strips_only_macra() -> None:
    """The transform removes the macron and leaves the letters it marked."""
    assert strip_macra('rōsa') == 'rosa'
    assert strip_macra('Aenēās') == 'Aeneas'


def test_a_word_printed_with_v_aligns_its_reading() -> None:
    """A printed `v` is a consonant, so a reading aligned to that spelling is not silent.

    The key of `virum` is `uirum`, which has one more vowel letter than the word as printed.
    Counting the key therefore rejects every reading of the word and scores its vowels silent.
    """
    line = _line((('virum', (('vi', Weight.LONG), ('rum', Weight.LONG))),))
    lexicon = _lexicon((Length.LONG, Length.SHORT), key='uirum')
    report = measure_quantity([line], _profiles(), lexicon, _rules())
    assert report.determinable == 1
    assert report.silent == 0
    assert report.correct == 1

