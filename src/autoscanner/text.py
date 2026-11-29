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

#: Long vowels, and the plain vowel each stands for. The macron is quantity, not spelling,
#: so it is recorded on the letter rather than folded away silently.
MACRA = {
    'ā': 'a',
    'ē': 'e',
    'ī': 'i',
    'ō': 'o',
    'ū': 'u',
    'ȳ': 'y',
}


def fold(char: str) -> tuple[str, bool]:
    """Return the plain lowercase letter *char* stands for, and whether it was marked long.

    Case and macra are removed here. Nothing else is: the folds that turn ``v`` into ``u``
    and ``j`` into ``i`` belong to an orthographic profile, because they are conventions of
    a text rather than properties of Latin.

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
    plain, _ = fold(char)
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
