"""The characters Latin verse is printed in, and what each one stands for.

This module knows about characters, not about words. It answers two questions: is this
character a Latin letter, and what letter does it represent once case and macra are set
aside. Which letter a ``u`` or an ``i`` *is* — vowel or consonant — is a question about a
word, and is decided later, from context, never from how the text prints it.
"""

from __future__ import annotations

import unicodedata

#: The vowels, including ``y``, which Latin uses for Greek words.
VOWELS = frozenset('aeiouy')

#: The Greek and Greek Extended blocks, which the corpus uses where a poem quotes Greek.
GREEK_RANGES = ((0x0370, 0x03FF), (0x1F00, 0x1FFF))

#: The combining iota, which Greek prints under a vowel and which is a second letter.
IOTA_SUBSCRIPT = '\u0345'

#: Long vowels, and the plain vowel each stands for. The macron is quantity, not spelling,
#: so it is recorded on the letter rather than normalised away silently.
MACRA = {
    'ā': 'a',
    'ē': 'e',
    'ī': 'i',
    'ō': 'o',
    'ū': 'u',
    'ȳ': 'y',
}


def normalise_char(char: str) -> tuple[str, bool]:
    """Return the plain lowercase letter *char* stands for, and whether it was marked long.

    Case and macra are removed here. Nothing else is: the normalisations that turn ``v``
    into ``u`` and ``j`` into ``i`` belong to an orthographic profile, because they are
    conventions of a text rather than properties of Latin.

    Args:
        char: One character as printed.

    Returns:
        The lowercase letter without its macron, and whether the source carried one.
    """
    lower = char.lower()
    plain = MACRA.get(lower, lower)
    return plain, lower in MACRA


def is_letter(char: str) -> bool:
    """Return whether *char* is a Latin letter, plain or marked.

    Greek characters, digits, punctuation and editorial marks are not letters, and a caller
    that drops them is expected to say so.

    Args:
        char: One character as printed.

    Returns:
        True if the character represents a Latin letter.
    """
    plain, _ = normalise_char(char)
    return len(plain) == 1 and plain.isascii() and plain.isalpha()


def is_foreign_letter(char: str) -> bool:
    """Return whether *char* is a letter of another script, such as Greek.

    The corpus quotes Greek in some of its poems, and a Greek word is not an unscannable
    Latin word: it is a word this analyser does not read yet. The distinction matters
    because the two are reported as different strata.

    Args:
        char: One character as printed.

    Returns:
        True if the character is a letter outside the Latin alphabet.
    """
    if is_letter(char):
        return False
    decomposed = unicodedata.normalize('NFD', char)
    return any(unicodedata.category(piece).startswith('L') for piece in decomposed)


def is_greek_letter(char: str) -> bool:
    """Return whether *char* is a letter of the Greek alphabet.

    The corpus quotes Greek in Greek script rather than transliterating it, and a Greek
    word is read through its own profile. The test is on the character's block, so an
    accented or breath-marked vowel counts as the letter it is written with.

    Args:
        char: One character as printed.

    Returns:
        True if the character lies in the Greek or Greek Extended block.
    """
    code = ord(char)
    return any(low <= code <= high for low, high in GREEK_RANGES)


def decompose(char: str) -> tuple[str, tuple[str, ...]]:
    """Return the lowercase base character *char* is written with, and its combining marks.

    A Greek vowel is printed as one precomposed character that carries its accent and
    breathing: ``ἄ`` is *alpha* with a smooth breathing and an acute. The base character is
    what the analyser reads, so the marks are returned separately rather than normalised away
    silently.

    Args:
        char: One character as printed.

    Returns:
        The base character, lowercased, and the combining marks that followed it.
    """
    pieces = unicodedata.normalize('NFD', char.lower())
    return pieces[0], tuple(pieces[1:])
