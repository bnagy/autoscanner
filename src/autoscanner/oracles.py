"""Pedecerto as a second opinion, and the comparison that turns two answers into a verdict.

The corpus's own scansion is called gold throughout and is treated as an opinion rather than as
truth, which is why every measurement carries a second one. Pedecerto is that second opinion: its
files give each word a run of slots naming the foot and the place in it, a caesura code `wb` and a
figure `mf` whose three values are elision, prodelision and hiatus.

Its licence is CC BY-NC-ND 4.0, so it is an evaluation oracle only: nothing derived from it is
published, which `docs/data.md` records. The reader here holds no data of its own, and anything it
produces is gitignored with the rest of `artefacts/`.

Two weight sequences are compared position by position: `agree` leaves out the positions the caller
names in `free`, which are the free anceps positions a meter marks `X`. A scanner is not wrong to
call such a position heavy where the meter allows it to be light.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path

from autoscanner.orthography import OrthographyProfiles, normalise

#: What a pedecerto slot code says about the syllable's weight. ``X`` is the line-final anceps.
SLOTS: dict[str, str] = {'A': 'S', 'T': 'S', 'b': 'w', 'c': 'w', 'X': 'x'}


def slots_of(sy: str) -> list[str]:
    """Return the slots a pedecerto ``sy`` string names.

    The string is a run of foot numbers with a slot letter after each, such as ``1A1b1c2A``, which
    is four slots and not one.

    Args:
        sy: The ``sy`` attribute of a pedecerto word.

    Returns:
        The slots, in order.
    """
    return [slot for slot in re.findall(r'\d+[A-Za-z]', sy) if slot[-1] in SLOTS]


@dataclass(frozen=True, slots=True)
class PedecertoWord:
    """One word of a pedecerto line: its slots, its caesura code and its figure."""

    text: str
    letters: str
    slots: tuple[str, ...]
    wb: str
    mf: str

    @property
    def marks(self) -> str:
        """Return the word's weights, as the comparison letters.

        Returns:
            One ``S`` or ``w`` per slot, with ``x`` where pedecerto leaves the weight open.
        """
        return ''.join(SLOTS[slot[-1]] for slot in self.slots)


def load_pedecerto(
    path: Path, profiles: OrthographyProfiles
) -> dict[tuple[str, str], tuple[PedecertoWord, ...]]:
    """Read pedecerto's scansions of one work.

    Args:
        path: The XML file to read.
        profiles: The orthographies a word is read in.

    Returns:
        The words of each line, keyed by book and line number as text.
    """
    root = ElementTree.parse(path).getroot()
    out: dict[tuple[str, str], tuple[PedecertoWord, ...]] = {}
    for division in root.iter('division'):
        book = str(division.get('title', ''))
        for line in division.iter('line'):
            words = []
            for word in line.iter('word'):
                text = word.text or ''
                letters = normalise(text, profiles.for_text(text)).normalised
                words.append(
                    PedecertoWord(
                        text=text,
                        letters=letters,
                        slots=tuple(slots_of(word.get('sy', ''))),
                        wb=str(word.get('wb', '')),
                        mf=str(word.get('mf', '')),
                    )
                )
            out[(book, str(line.get('name', '')))] = tuple(words)
    return out


def agree(ours: str, theirs: str, free: frozenset[int] = frozenset()) -> bool:
    """Return whether two weight sequences say the same thing.

    Positions a shape marks `X` are free anceps positions and are left out of the comparison; every
    other position is compared literally. Callers pass the free positions from the template, so
    the comparison has no separate line-final rule.

    Args:
        ours: The scanned sequence.
        theirs: The oracle's sequence.
        free: The zero-based positions to leave out of the comparison.

    Returns:
        True when the sequences agree on every position compared.
    """
    if len(ours) != len(theirs):
        return False
    return all(
        index in free or ours[index] == theirs[index] for index in range(len(ours))
    )
