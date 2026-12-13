"""Scan a line of dactylic hexameter, choosing divisions and weights together.

The spike in ``oracle_budget.py`` measured what it costs to choose each word's analysis without
the line; this module chooses them with it. Every word offers the readings its lattice and its
weights allow, the meter states which sequences of weights are legal, and a search composes the
two: it keeps, at each word and each position of the template, only the cheapest way of arriving
there, so the choice of division and the choice of weight are made by one decision.

Three phenomena take a syllable out of the sequence. All three are inferred from the text rather
than read from gold, because gold's marks are one opinion and this project may disagree.

``standard``
    a word-final vowel, or a vowel and ``m``, is lost before a word beginning with a vowel or
    ``h``, and the consonants that stood before it close the preceding syllable.
``prodelision``
    the initial vowel of ``est`` or ``es`` is lost after an elidable word, so the host keeps its
    own vowel and the letters of ``st`` close it.
``enclitic``
    the same loss in a word ending in ``-que``, kept apart because the word break it stands at
    is claimed not to disappear with it.

All 5,405 elisions gold records in the Aeneid are the word's last syllable, whose nucleus is one
of ``a``, ``e``, ``i``, ``o`` and ``u`` optionally followed by ``m``, before a word beginning with
a vowel (5,028) or ``h`` (377); measured 2026-12-01 from the artefact. That is the rule
implemented here, so the three types differ in what they say about the word break rather than in
what they take out of the line.

The one part of the context a word cannot see for itself is the weight of its last syllable, which
depends on the consonants that follow it. A reading therefore leaves the last weight open, and the
search carries whether the word after a word is expected to leave no syllable behind: a word that
elides still hands the preceding syllable its own consonants, and a word fully elided hands on the
consonants that remain.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

import audit
from decoder import (
    HYPERMETRIC,
    OK,
    PARTIAL,
    UNSCANNABLE,
    Boundary,
    Scan,
    _alternatives,
    _fragment,
    _licences,
    _prune,
    _result,
    _solve,
    _stretched,
)
from lattice import (
    CONSONANT,
    VOWEL,
    Elided,
    Elision,
    Option,
    Reading,
    Split,
    Token,
    _elidable,
    _final_m,
    _following,
    _kind,
    _OneWord,
    _runs,
    _silence,
    _silence_owed,
    _spelt_consonant,
    _text,
    _texts,
    _vowel_slots,
    _weights,
    opens_consonantally,
)
from meter import (
    completion_cost,
)

from autoscanner import clitics as enclitics
from autoscanner import prices
from autoscanner.counts import Counts, cuts_of
from autoscanner.model import Weight
from autoscanner.nuclei import Nuclei, NucleusChoice
from autoscanner.orthography import (
    NormalisedWord,
    OrthographyProfile,
    OrthographyProfiles,
    normalise,
)
from autoscanner.quantity import (
    Length,
    Lexicon,
    PositionRules,
    weight_options,
    weightings,
)
from autoscanner.quantity import (
    Reading as Evidence,
)
from autoscanner.roles import Roles
from autoscanner.syllabify import (
    Clusters,
    Division,
    SyllableRules,
    divisions,
    roles,
)
from autoscanner.text import VOWELS


def starts_of(token: Token, reading: Reading) -> str | None:
    """Return what a reading makes of a word-initial `i` or `u`, when the word has one.

    Args:
        token: The word the reading belongs to.
        reading: The reading whose first syllable is asked about.

    Returns:
        ``vowel`` when the letter is the first syllable's nucleus, ``consonant`` when it heads

        that syllable, and None when the word does not begin with such a letter.
    """
    if not reading.syllables or token.letters[:1] not in ('i', 'u'):
        return None
    return VOWEL if reading.syllables[0].nucleus.places[:1] == (0,) else CONSONANT


def _stated_long(letters: str, evidence: Sequence[Evidence]) -> frozenset[int]:
    """Return the vowel letters some reading of a word states are long.

    A text scanned in earnest carries no macra, so the only macron a run can know is the one its
    dictionary spells. One source stating a vowel long is enough: a mark is evidence of length, and
    a source that prints nothing has said nothing, so its silence does not weigh against it. A pair
    of adjacent vowels with a long letter in it is therefore not one nucleus, since a diphthong's
    letters are not separately long -- and two longs in one pair settle it twice over.

    Ablated 2026-12-13: without the inference the Aeneid agrees on six fewer lines and Seneca's
    `ia6g` on two, and the Epodes do not move; with the join surcharge off as well the Aeneid is no
    worse, so the two are one rule's evidence and its price.

    Args:
        letters: The word's normalised letters.
        evidence: The lexicon's readings for it.

    Returns:
        The letter indices some reading states are long.
    """
    if not evidence:
        return frozenset()
    slots: list[int] = []
    for index, char in enumerate(letters):
        if char in VOWELS and not (char == 'u' and index and letters[index - 1] == 'q'):
            slots.append(index)
    out = []
    for ordinal, position in enumerate(slots):
        stated = [
            reading.lengths[ordinal] for reading in evidence if ordinal < len(reading.lengths)
        ]
        if Length.LONG in stated:
            out.append(position)
    return frozenset(out)


class Reader:
    """Reads words into the options the line allows, caching the part that needs no context."""

    def __init__(
        self,
        profiles: OrthographyProfiles,
        rules: SyllableRules,
        position: PositionRules,
        lexicon: Lexicon,
        counts: Counts | None = None,
        clitics: tuple[enclitics.Clitic, ...] = (),
        compressions: Mapping[str, tuple[tuple[str, ...], tuple[Weight, ...]]] | None = None,
        nuclei: Nuclei | None = None,
        clusters: Clusters | None = None,
        entails: bool = False,
        roles: Roles | None = None,
    ) -> None:
        """Store the knowledge a reading is built from.

        Args:
            profiles: The orthographies words are read in.
            rules: The syllable rules that produce the divisions.
            position: The rules that make a syllable heavy.
            lexicon: The lexicon whose readings weight a vowel.
            counts: The syllable counts the corpus uses forms with, where it says so plainly.
            clitics: The enclitics a token may be split into, which is how a compound the
                dictionaries miss reaches the form its host owns.
            compressions: The readings kept in the knowledge base for lines nothing else will scan.
            nuclei: The corpus's record of each pair of adjacent vowels, which prices a join.
            clusters: The corpus's record of each run of consonants, which prices a coda.
            entails: Whether each reading pays what its vowel pairs entail as it is built, so that
                the search optimises the charge rather than a re-rank adding it afterwards.
            roles: The corpus's record of what an `i` or `u` is at each position, which prices the
                choice between the two roles, or None to price it with the flat amounts.
        """
        self.profiles = profiles
        self.rules = rules
        self.position = position
        self.lexicon = lexicon
        self.counts = counts if counts is not None else Counts.empty()
        self.clitics = clitics
        self.compressions = dict(compressions or {})
        self.nuclei = nuclei
        self.clusters = clusters
        self.entails = entails
        self.roles = roles
        self._index = enclitics.SetIndex(lexicon.entries)
        self._cache: dict[str, tuple[Reading, ...]] = {}

    def readings(self, text: str) -> tuple[Reading, ...]:
        """Return every division and weighting of a word, cheapest first.

        The last syllable of every reading keeps an open weight, because it is the line that
        decides it; what is settled here is the division, the vowels' lengths and every other
        syllable's weight.

        Args:
            text: The word as printed.

        Returns:
            The readings, or nothing when the word has no division at all.
        """
        known = self._cache.get(text)
        if known is not None:
            return known
        profile = self.profiles.for_text(text)
        word: NormalisedWord = normalise(text, profile)
        evidence = self.lexicon.readings(word.normalised)
        out: list[Reading] = []
        lattice = divisions(
            word,
            profile,
            self.rules,
            clusters=self.clusters,
            known_long=_stated_long(word.normalised, evidence),
        )
        split = None if evidence else self._split(word)
        if split is not None:
            evidence = split.evidence
        hard: frozenset[int] = frozenset() if split is None else split.consonants
        view = _OneWord(evidence) if evidence else self.lexicon
        counted = self.counts.of(word.normalised)
        hosted = None if split is None else self.counts.of(split.host)
        recorded = None
        if counted is not None and counted.share >= 0.9:
            recorded = cuts_of(counted.division, word.normalised)
        owed = _silence_owed(word, lattice, view, self.position)
        opens = opens_consonantally(word.normalised) or _spelt_consonant(word)
        variants: list[frozenset[int]] = [hard]
        if opens:
            # The letter may be the consonant it usually is, and then it heads the first
            # syllable rather than filling a slot of its own. Both readings are offered;
            # the line decides which, and the decision binds what the next word does.
            variants.append(hard | {0})
        for hard in variants:
            for division in lattice.divisions:
                if any(division.roles[index] != 'consonant' for index in hard):
                    # The enclitic is a known string, so a division that makes a vowel of one of its
                    # consonants is not a reading of this token, however cheap it would be.
                    continue
                extra = self._licence(word, division, profile)
                for weighting in weightings(word, division, view, self.position, consonants=hard):
                    penalty = 0
                    charged: tuple[str, ...] = ()
                    if counted is not None:
                        penalty = prices.COUNT_PENALTY * abs(
                            len(weighting.syllables) - counted.syllables
                        )
                        if penalty:
                            # The count the corpus uses the form with is named wherever it
                            # was spent, so that a line which contradicts one says so in its
                            # record.
                            charged = (f'count:{counted.syllables}',)
                    elif hosted is not None and split is not None:
                        # The host is a word in its own right, so the count the corpus uses
                        # it with is evidence about the host and not about the token the
                        # enclitic made.
                        host_syllables = len(weighting.syllables) - split.syllables
                        penalty = prices.COUNT_PENALTY * abs(host_syllables - hosted.syllables)
                        if penalty:
                            charged = (f'count:{hosted.syllables}',)
                    if recorded is not None:
                        # The division the corpus uses the form with is evidence about the
                        # boundaries, and a boundary one side draws and the other does not is
                        # what it costs.
                        penalty += prices.DIVISION_PENALTY * len(set(division.cuts) ^ set(recorded))
                    silence = _silence(weighting.syllables)
                    # Every weighting of a word whose evidence is silent owes the flat charge,
                    # and has its own per-syllable charges taken back, so that silence is paid
                    # once for the word and cannot decide how long it is. A weighting that fell
                    # back to silence of its own owes the same, since there the per-syllable
                    # charge is all there is.
                    charge = prices.SILENT_WORD_COST if silence or owed else 0
                    rules = (
                        (*weighting.rules, *charged, f'clitic:{split.tag}')
                        if split
                        else (*weighting.rules, *charged)
                    )
                    if 0 in hard or not opens:
                        licence = 0
                    elif self.roles is not None:
                        onset = self.roles.charge(word.normalised[:1], True, False)
                        licence = prices.VOWEL_ONSET_COST if onset is None else onset
                    else:
                        licence = prices.VOWEL_ONSET_COST
                    out.append(
                        Reading(
                            syllables=weighting.syllables,
                            cost=weighting.cost
                            + licence
                            + division.cost
                            + extra
                            + penalty
                            - silence
                            + charge,
                            cuts=division.cuts,
                            rules=rules,
                            elidable=_elidable(weighting.syllables[-1]),
                        )
                    )
        # By cost, and by nothing else: a reading's length was once the secondary key here, on the
        # theory that the shortest reading of an equal cost is the likeliest. Measured 2026-12-11
        # over Horace's strophe, Seneca's senarii and the Aeneid it changed no line on any of the
        # three, so it is gone rather than kept on faith.
        out.sort(key=lambda reading: reading.cost)
        self._cache[text] = tuple(out)
        return self._cache[text]

    def _split(self, word: NormalisedWord) -> Split | None:
        """Return the readings a token's host licenses, with its enclitic's lengths appended.

        Latin writes an enclitic into the word before it, so `studiisque` is one token that no
        dictionary holds while `studiis` is one that every dictionary holds. The splitter in
        `clitics` says where the enclitic begins and what evidence supports the reading; this turns
        the best-supported split into readings of the whole token, so that the evidence reaches the
        reader instead of the token being analysed as a word nobody has ever seen.

        The enclitic is a known string, so its own spelling settles which of its letters is a
        consonant. `-ve` prints a `v` that normalisation folds to a vowel letter, and a slot counted
        for it would ask every reading of the token for a length that does not exist, which is why
        that slot is reported back rather than left to the vowel count.

        Args:
            word: The token's normalised letters.

        Returns:
            The split, with the readings of the token, the letters the enclitic makes consonantal
            and how many syllables it takes; `None` when no split is licensed.
        """
        if not self.clitics:
            return None
        slots = _vowel_slots(word.normalised)
        # The splitter works on letters, and a token arrives with whatever punctuation its line
        # carries: `tabulaeque,` is split by it at `tabulaeq` + `ue,` unless the comma goes first.
        for analysis in enclitics.split(word.normalised, self._index, self.clitics):
            if analysis.clitic is None or len(analysis.words) != 2:
                continue
            host, clitic = analysis.words
            found = self.lexicon.readings(host)
            if not found:
                continue
            tail = tuple(Length(value) for value in analysis.clitic.lengths)
            hard = frozenset(
                analysis.host_end + offset
                for offset, (normal, printed) in enumerate(
                    zip(clitic, analysis.clitic.written, strict=False)
                )
                if normal in VOWELS and printed not in VOWELS
            )
            out = []
            for reading in found:
                lengths = (*reading.lengths, *tail)
                if len(lengths) != slots - len(hard):
                    continue
                out.append(
                    Evidence(
                        lemma=reading.lemma,
                        pos=reading.pos,
                        tags=(*reading.tags, 'enclitic'),
                        lengths=lengths,
                        source=reading.source,
                        evidence=f'split:{clitic}',
                        provisional=reading.provisional,
                    )
                )
            if out:
                return Split(
                    evidence=tuple(out),
                    consonants=hard,
                    host=host,
                    clitic=clitic,
                    syllables=len(tail),
                )
        return None

    def _licence(
        self, word: NormalisedWord, division: Division, profile: OrthographyProfile
    ) -> int:
        """Return what the decoder charges for the readings a division takes.

        A vowel pair the profile calls a diphthong is not charged: the lattice already says the two
        letters stand as one nucleus, and the meter has nothing to add. A pair it does not is a
        synizesis, and that is the decoder's to price.

        Args:
            word: The normalised word the division belongs to.
            division: One of the word's divisions, with the rules that produced it.
            profile: The orthography the word is read in.

        Returns:
            The cost of the glides it resolved, the vowels it joined and the doubled ones it split.
        """
        open_roles = roles(word)
        letters = word.normalised
        glides = 0
        for index, (before, after) in enumerate(zip(open_roles, division.roles, strict=True)):
            if before != 'ambiguous':
                continue
            letter = letters[index]
            if self.roles is not None:
                price = self.roles.charge(letter, index == 0, after == 'consonant')
                if price is not None:
                    glides += price
                    continue
            if after != 'consonant':
                continue
            following = letters[index + 1 : index + 2]
            price = None
            if self.nuclei is not None and following in VOWELS:
                pair = letters[index : index + 2]
                price = self.nuclei.charge(
                    pair, letters.endswith(pair), NucleusChoice.JOINED
                )
            if price is not None:
                # A consonantal i or u before a vowel is the same merge a join prices, read with
                # the consonant in the onset, so the corpus's share for the pair is the price of
                # the merge whichever of the two readings takes it.
                glides += price
            elif index == 0:
                glides += prices.GLIDE_ONSET_COST
            else:
                glides += prices.GLIDE_I_COST if letter == 'i' else prices.GLIDE_U_COST
        joins = 0
        for rule in division.rules:
            if not rule.startswith('join:'):
                continue
            pair = rule[5:]
            if profile.join_cost(pair) == 0:
                # The profile already reads this pair as one nucleus, which is its preferred
                # analysis rather than evidence, so the corpus's share has nothing to add. Charging
                # it anyway costs the Aeneid two lines in a two-thousand-line sample, measured
                # 2026-12-11, because `oe` at 89% joined is charged two.
                continue
            price = (
                self.nuclei.charge(pair, word.normalised.endswith(pair), NucleusChoice.JOINED)
                if self.nuclei
                else None
            )
            joins += prices.JOIN_COST if price is None else price
        letters = word.normalised
        geminates = sum(
            prices.GEMINATE_COST
            for rule in division.rules
            if rule.startswith('join:') and len(rule) == 7 and rule[5] == rule[6] != 'e'
        )
        splits = sum(
            prices.EE_SPLIT_COST
            for index in range(len(letters) - 1)
            if letters[index] == 'e'
            and letters[index + 1] == 'e'
            and index + 1 in division.cuts
        )
        opening = 0
        if self.nuclei is not None and len(letters) > 1 and 1 in division.cuts:
            pair = letters[:2]
            if pair[0] in VOWELS and pair[1] in VOWELS:
                # A pair the corpus keeps whole wherever it opens a word is one a division
                # should not part: `Eur-` is a diphthong and `e-um` is not.
                price = self.nuclei.charge(
                    pair,
                    letters.endswith(pair),
                    NucleusChoice.SPLIT,
                    initial=True,
                    after=letters[2:3],
                )
                if price is not None:
                    opening = price
        return glides + joins + geminates + splits + opening


    def options(
        self,
        token: Token,
        following: str,
        next_token: Token | None,
        after_silent: bool,
        prodelided: bool = False,
        desperate: bool = False,
    ) -> tuple[Option, ...]:
        """Return every way a word may fill its place, given what follows it.

        Args:
            token: The word.
            following: The consonants that follow the word, which weight its last syllable.
            next_token: The word after it, or None at the end of the line.
            after_silent: Whether *following* assumes the next word leaves no syllable.
            prodelided: Whether the word before it may lose this word's initial vowel, which is
                the one way an ``est`` contributes no syllable of its own.
            desperate: Whether the readings kept for a line nothing else will scan are offered.

        Returns:
            The options, cheapest first.
        """
        soft = next_token is not None and next_token.soft
        tail = next_token.letters[1:] if next_token is not None and next_token.est else ''
        found: dict[tuple[tuple[Weight, ...], str], Option] = {}
        if prodelided:
            self._keep(
                found,
                token,
                Option(
                    weights=(),
                    syllables=(),
                    cost=0,
                    cuts=(),
                    rules=('prodelision',),
                    elision=Elided(
                        kind=Elision.PRODELISION,
                        onset='',
                        residual=token.letters[:1],
                        break_at=0,
                    ),
                    after_silent=after_silent,
                ),
            )
        for reading in self.readings(token.text):
            self._plain(found, token, reading, following, soft, after_silent)
            if soft and reading.elidable:
                self._elided(found, reading, following, token, after_silent)
            if tail and reading.elidable:
                self._prodelided(found, reading, tail, after_silent, token)
        if desperate:
            licence = self.compressions.get(token.letters)
            if licence is not None:
                syllables, weights = licence
                option = Option(
                    weights=weights,
                    syllables=syllables,
                    cost=prices.COMPRESSION_COST,
                    cuts=(),
                    rules=('compression',),
                    after_silent=after_silent,
                )
                if self.entails and self.nuclei is not None:
                    option = replace(
                        option, cost=option.cost + audit.pair_cost(token, option, self.nuclei)
                    )
                found[(weights, 'compression')] = option
        return tuple(sorted(found.values(), key=lambda option: option.cost))

    def _keep(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        token: Token,
        option: Option,
    ) -> None:
        """Record an option if it is cheaper than the one already known for its shape.

        When the run asks the reader to pay what a reading's structures entail, the pair charge is
        added before the comparison, so two readings with the same weights but different divisions
        are compared on what they really cost.

        Args:
            found: The options gathered so far.
            token: The word the option belongs to.
            option: The option to record.
        """
        if self.entails and self.nuclei is not None:
            option = replace(
                option, cost=option.cost + audit.pair_cost(token, option, self.nuclei)
            )
        key = (option.weights, option.elision.kind if option.elision else '')
        known = found.get(key)
        if known is None or option.cost < known.cost:
            found[key] = option

    def _plain(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        token: Token,
        reading: Reading,
        following: str,
        soft: bool,
        after_silent: bool,
    ) -> None:
        """Record the readings that keep every syllable of the word.

        A word that could have elided and did not stands in hiatus, which costs more than
        eliding does.

        Args:
            found: The options gathered so far.
            token: The word the reading belongs to.
            reading: The reading to finish.
            following: The consonants that follow the word.
            soft: Whether the next word begins with a vowel or ``h``.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        last = reading.syllables[-1]
        starts = starts_of(token, reading)
        licence = prices.HIATUS_COST if soft and reading.elidable else 0
        if soft and last.coda.endswith('m'):
            # A final -m before a vowel is not a consonant of the next syllable: it elides, or in
            # hiatus the syllable is heavy by the rule for final -m (Allen p. 30). Anything else
            # would make `circum` light before `dea`.
            for weight, extra, tag in _final_m(last):
                self._keep(
                    found,
                    token,
                    Option(
                        weights=(*_weights(reading.syllables[:-1]), weight),
                        syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                        cost=reading.cost + extra + licence,
                        cuts=reading.cuts,
                        rules=(*reading.rules, tag),
                        after_silent=after_silent,
                        starts=starts,
                    ),
                )
            return
        weights = weight_options(last.nucleus, last.coda, following, False, self.position, True)
        for weight, extra, tag in weights:
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, last.coda)),
                    cost=reading.cost + extra + licence,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag),
                    after_silent=after_silent,
                    starts=starts,
                ),
            )

    def _elided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        following: str,
        token: Token,
        after_silent: bool,
    ) -> None:
        """Record the readings that elide the word's last syllable.

        The letters the elided syllable began with are still pronounced, so they close the
        syllable before it: ``multum`` losing ``um`` leaves ``mult``, closed by ``lt``.

        Args:
            found: The options gathered so far.
            reading: The reading to elide.
            following: The consonants that follow the word.
            token: The word, whose spelling says whether the elision is an enclitic's.
            after_silent: Whether the next word is expected to leave no syllable.
        """
        last = reading.syllables[-1]
        kept = reading.syllables[:-1]
        kind = _kind(token)
        onset = last.onset
        residual = last.nucleus.letters + last.coda
        if not kept:
            self._keep(
                found,
                token,
                Option(
                    weights=(),
                    syllables=(),
                    cost=reading.cost + prices.ELISION_COST,
                    cuts=(),
                    rules=(*reading.rules, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                    starts=starts_of(token, reading),
                ),
            )
            return
        for weight, extra, tag in weight_options(
            kept[-1].nucleus, kept[-1].coda, last.onset + following, False, self.position, True
        ):
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(kept[:-1]), weight),
                    syllables=(*_texts(kept[:-1]), _text(kept[-1], kept[-1].coda)),
                    cost=reading.cost + extra + prices.ELISION_COST,
                    cuts=reading.cuts[:-1],
                    rules=(*reading.rules, tag, 'elision'),
                    elision=Elided(kind=kind, onset=onset, residual=residual, break_at=0),
                    after_silent=after_silent,
                    starts=starts_of(token, reading),
                ),
            )

    def _prodelided(
        self,
        found: dict[tuple[tuple[Weight, ...], str], Option],
        reading: Reading,
        tail: str,
        after_silent: bool,
        token: Token,
    ) -> None:
        """Record the readings that keep the word and absorb the next word's tail.

        Prodelision runs the other way round from an elision: the host keeps its own vowel and
        the consonants of ``est`` close it, so ``data est`` scans ``da|tast``.

        Args:
            found: The options gathered so far.
            reading: The reading whose last syllable absorbs the tail.
            tail: The letters of the following ``est`` or ``es`` after its initial vowel.
            after_silent: Always true, since the word after is the one losing a syllable.
            token: The word the option belongs to.
        """
        last = reading.syllables[-1]
        closing = last.coda + tail
        for weight, extra, tag in weight_options(last.nucleus, '', closing, False, self.position):
            self._keep(
                found,
                token,
                Option(
                    weights=(*_weights(reading.syllables[:-1]), weight),
                    syllables=(*_texts(reading.syllables[:-1]), _text(last, closing)),
                    cost=reading.cost + extra + prices.PRODELISION_COST,
                    cuts=reading.cuts,
                    rules=(*reading.rules, tag, 'prodelision'),
                    after_silent=after_silent,
                ),
            )


def _option_sets(
    tokens: Sequence[Token], reader: Reader, desperate: bool = False
) -> tuple[tuple[Option, ...], ...]:
    """Return every option of every word, cheap answers first.

    A word's last syllable is weighted against what follows it, and what follows differs when the
    next word leaves no syllable behind. Both readings are generated whenever they differ, and
    each option records which one it was built from. *desperate* adds the readings the knowledge
    base keeps for a line nothing else will scan.

    Args:
        tokens: The line's words.
        reader: The reader that turns a word into readings.
        desperate: Whether the readings kept for an unscannable line are offered.

    Returns:
        One tuple of options per word.
    """
    out = []
    for index, token in enumerate(tokens):
        following = tokens[index + 1] if index + 1 < len(tokens) else None
        prodelidable = following is not None and following.est and token.elidable
        prodelided = index > 0 and token.est and tokens[index - 1].elidable
        found: dict[tuple[tuple[Weight, ...], str, bool], Option] = {}
        for after_silent in (False, True):
            for run, requires in _runs(tokens, index, after_silent):
                if after_silent and run == _following(tokens, index, False) and not prodelidable:
                    continue
                for option in reader.options(
                    token, run, following, after_silent, prodelided, desperate
                ):
                    if requires is not None:
                        option = replace(option, requires=requires)
                    key = (
                        option.weights,
                        option.elision.kind if option.elision else '',
                        option.after_silent,
                    )
                    known = found.get(key)
                    if known is None or option.cost < known.cost:
                        found[key] = option
        out.append(tuple(sorted(found.values(), key=lambda option: option.cost)))
    return tuple(out)


def scan_line(
    tokens: Sequence[Token],
    reader: Reader,
    alternatives: int = 1,
    boundary: Boundary | None = None,
) -> Scan:
    """Scan one line, assuming it is a hexameter.

    The line is tried as a whole verse first, then as one syllable more than a verse, then with the
    readings the knowledge base keeps for a line nothing else will scan, then as a fragment of one.
    A line that is none of those is reported as unscannable rather than forced into the nearest
    shape. A line rescued by a kept reading records which word needed it, so that the tricks stay
    countable.

    Args:
        tokens: The line's words, in order.
        reader: The reader that turns a word into readings.
        alternatives: How many parses to keep. The cheapest is the scan; the rest are recorded in
            ``others``, for a report that wants to see what the next-best readings were.
        boundary: What moving from one word to the next costs, or None to price nothing.

    Returns:
        The scan, whose status is ``ok``, ``hypermetric``, ``partial`` or ``unscannable``.
    """
    if not tokens:
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='no words')
    options = _option_sets(tokens, reader)
    if any(not word for word in options):
        return Scan(status=UNSCANNABLE, cost=0, options=(), note='a word with no reading')
    if alternatives > 1:
        found_all = _alternatives(options, completion_cost, alternatives, boundary)
    else:
        single = _solve(options, completion_cost, boundary)
        found_all = [] if single is None else [single]
    if found_all:
        found = found_all[0]
        if _stretched(found[1]):
            # A verse that needed both licences is compared with the fragment it might be: the
            # fragment is a narrower claim about the words, so it is taken only when it is cheaper.
            fragment = _fragment(options, boundary)
            if fragment is not None and fragment[0] < found[0]:
                return replace(
                    _result(fragment, PARTIAL),
                    note='a fragment cheaper than a verse that needs a licence',
                )
        scan = _result(found, OK)
        others: list[Scan] = []
        seen = {scan.marks}
        for cost, path in found_all[1:]:
            other = _result((cost, path), OK)
            if other.marks in seen:
                continue
            seen.add(other.marks)
            others.append(other)
        return replace(scan, others=tuple(others))
    pruned = (*options[:-1], tuple(item for item in map(_prune, options[-1]) if item is not None))
    if pruned[-1]:
        found = _solve(pruned, completion_cost, boundary)
        if found is not None:
            return _result(found, HYPERMETRIC)
    desperate = _solve(_option_sets(tokens, reader, desperate=True), completion_cost, boundary)
    if desperate is not None:
        return replace(_result(desperate, OK), licences=_licences(tokens, desperate[1]))
    found = _fragment(options, boundary)
    if found is None or sum(len(option.weights) for option in found[1]) < 2:
        return Scan(
            status=UNSCANNABLE,
            cost=0,
            options=tuple(word[0] for word in options),
            note='no prefix of the template',
            path=False,
        )
    return _result(found, PARTIAL)







