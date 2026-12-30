"""The lemma and part of speech the parse cache gives each form, mined from UDPipe.

A lexicon row is one spelling with every reading either dictionary holds for it, and two readings
can come from different lemmas: `collis` is both the hill and the neck, beside the genitive of
`collis` itself. `spike/lemma_final.py` prefers the unmarked short final vowel only when one
source's readings for a row are one word's, so a row shared by two lemmas is left alone and a
reading from another source cannot switch the rule off. The cached LatinPipe parse of the whole
hypotactic corpus names a lemma and a universal part of speech for every token, and
`spike/mine_lemmas.py` counts those for each folded form. The count is a statement about the
corpus, not about one line, so it can choose the lemma a form belongs to where the dictionaries
cannot.

The rule is a majority vote and nothing more: the dominant `(lemma, pos)` is returned only when it
holds more than :data:`SHARE` of the form's tokens. A form whose tokens are split below that share
has no dominant analysis and is left untouched. The part of speech is kept beside the lemma because
the parse distinguishes `illuc` the adverb from the pronoun and the lexicon states a different
reading for each.

Measured 2026-12-15 over the Catullus and Aeneid scans at the `LEMMA_FINAL_COST` of half a point:
with the vote keyed on lemma and part of speech, Catullus' glycpher lines agree with gold on 250 of
259 against 243 without the table (61.1, 61.17, 61.73, 61.107, 61.162, 61.178 and 61.228; the
glyconic base exclusion lifts this to 251 with 61.103 and the hypermetric comparison to 252 with
61.122), the hendecasyllables on 539 of 552 against 536 (9.8, 45.8, 45.17 and 45.25 gained, 28.5
lost where gold
reads the masculine vocative `vappā` long), and the elegiacs, Catullus 64, the hexameter set and the
Aeneid are unchanged in line agreement. A lemma-only vote reaches fewer lines, and tolerating the
unknown rows of Lewis & Short to capture `collis` under it cost five hendecasyllable lines, which
is why the part of speech is part of the key.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

#: How much of a form's token count the dominant analysis must hold, strictly more than this.
SHARE = 0.8

#: How many tokens a form needs before its dominant analysis may be chosen at all.
ENOUGH = 5

#: How far another lemma's count must exceed a reading's before it is overwhelmingly rare.
RATIO = 100

#: How many leading letters of a lemma identify its root when the parse cache misspells it.
ROOT = 4

#: The universal tags the parse cache uses, mapped to the part of speech the lexicon states.
UPOS_TO_POS: Mapping[str, str] = {
    'ADJ': 'adj',
    'ADP': 'prep',
    'ADV': 'adv',
    'CCONJ': 'conj',
    'DET': 'det',
    'INTJ': 'intj',
    'NOUN': 'noun',
    'NUM': 'num',
    'PART': 'particle',
    'PRON': 'pron',
    'PROPN': 'name',
    'SCONJ': 'conj',
    'VERB': 'verb',
}


class LemmaSharesError(Exception):
    """A lemma-share artefact is malformed."""


def pos_of(upos: str) -> str:
    """Return the lexicon's part-of-speech name for a universal tag.

    Args:
        upos: The universal part of speech the parse cache states, such as ``NOUN``.

    Returns:
        The name the lexicon uses, lowercased; an unknown tag is kept lowercased as it stands.
    """
    return UPOS_TO_POS.get(upos, upos.lower())


@dataclass(frozen=True, slots=True)
class LemmaStat:
    """What the parse cache says about one form's lemma and part of speech."""

    lemma: str
    pos: str
    tokens: int


def _name(text: str) -> str:
    """Return a lemma or form as lowercase letters, with v/j folded to u/i."""
    return ''.join(
        character.casefold()
        for character in unicodedata.normalize('NFD', text)
        if character.isalpha()
    ).replace('v', 'u').replace('j', 'i')


@dataclass(frozen=True, slots=True)
class LemmaShares:
    """The parse cache's counts of a form's ``(lemma, pos)`` analyses."""

    entries: Mapping[str, tuple[LemmaStat, ...]]
    totals: Mapping[str, int] = field(default_factory=dict)
    roots: Mapping[str, int] = field(default_factory=dict)

    def dominant(self, key: str) -> LemmaStat | None:
        """Return the analysis that holds more than :data:`SHARE` of a form's tokens.

        Args:
            key: The form's folded letters, as the lexicon keys readings by.

        Returns:
            The dominant analysis, or None when the form is absent, has too few tokens, or is
            split across analyses none of which reaches the share.
        """
        found = self.entries.get(key)
        if not found:
            return None
        total = sum(entry.tokens for entry in found)
        if total < ENOUGH:
            return None
        top = max(found, key=lambda entry: entry.tokens)
        return top if top.tokens / total > SHARE else None

    @classmethod
    def empty(cls) -> LemmaShares:
        """Return a table with no forms.

        Returns:
            A table that answers None for every form.
        """
        return cls(entries={})

    def overwhelmingly_rare(self, key: str, lemma: str) -> bool:
        """Return whether another lemma of *key* is at least 100:1 more frequent.

        The comparison uses each lemma's total whole-corpus count, not its count for this form
        alone. The parse cache misspells rare lemmas, so a genuine lemma can be absent from a form's
        own row while still being well attested elsewhere; `eripio` is 283 tokens elsewhere though
        the parser calls the form `erieo`.

        Args:
            key: The form's folded letters.
            lemma: The lemma of the reading being tested.

        Returns:
            True when the form has a more common lemma and the reading's lemma has zero corpus
            tokens or at most one hundredth of the most common competing lemma's count.
        """
        found = self.entries.get(key)
        if not found or _name(lemma) == key:
            return False
        counts = self.totals
        if not counts:
            counts = {}
            for rows in self.entries.values():
                for stat in rows:
                    normal = _name(stat.lemma)
                    counts[normal] = counts.get(normal, 0) + stat.tokens
        roots = self.roots
        if not roots:
            roots = {}
            for name, tokens in counts.items():
                prefix = name[:ROOT]
                if len(prefix) == ROOT:
                    roots[prefix] = roots.get(prefix, 0) + tokens

        def count_of(name: str) -> int:
            prefix = name[:ROOT]
            if len(prefix) == ROOT:
                return roots.get(prefix, counts.get(name, 0))
            return counts.get(name, 0)

        mine = count_of(_name(lemma))
        top = max([mine, *(count_of(_name(stat.lemma)) for stat in found)])
        return top > mine and (mine == 0 or top >= RATIO * mine)

    @classmethod
    def load(cls, path: Path) -> LemmaShares:
        """Read a lemma-share artefact.

        Args:
            path: The directory holding ``lemmas.jsonl``.

        Returns:
            The table, empty when the directory holds no artefact.

        Raises:
            LemmaSharesError: If a record is malformed, has no analyses or repeats a key.
        """
        entries: dict[str, tuple[LemmaStat, ...]] = {}
        totals: dict[str, int] = {}
        roots: dict[str, int] = {}
        source = path / 'lemmas.jsonl'
        if not source.exists():
            return cls.empty()
        with source.open(encoding='utf-8') as handle:
            for number, raw in enumerate(handle, start=1):
                record = json.loads(raw)
                try:
                    key = str(record['key'])
                    tokens = int(record['tokens'])
                    rows = tuple(
                        LemmaStat(
                            lemma=str(item[0]),
                            pos=str(item[1]),
                            tokens=int(item[2]),
                        )
                        for item in record['lemmas']
                    )
                except (KeyError, TypeError, ValueError, IndexError) as error:
                    raise LemmaSharesError(f'{source}:{number} is malformed: {raw!r}') from error
                if not key or not rows or tokens <= 0 or key in entries:
                    raise LemmaSharesError(f'{source}:{number} has a bad key or no analyses')
                entries[key] = tuple(
                    sorted(rows, key=lambda row: (-row.tokens, row.lemma, row.pos))
                )
                for row in rows:
                    normal = _name(row.lemma)
                    totals[normal] = totals.get(normal, 0) + row.tokens
                    prefix = normal[:ROOT]
                    if len(prefix) == ROOT:
                        roots[prefix] = roots.get(prefix, 0) + row.tokens
        return cls(entries=entries, totals=totals, roots=roots)
