# 0016 — Licensed poetic scansions are priced knowledge entries

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

The exclamation `io` is normally two syllables in hiatus, but the initial `Io` of the Catullus 61
refrain scans as one heavy syllable before `Hymen`. The scanner reached the right line pattern by
eliding the final `o` and leaving a long `i`, which depended on a long-`i` reading and did not
describe the licensed monosyllable. A replacement reading in `knowledge/exceptions.toml` would
replace every `io` reading, including the ordinary hiatus occurrences, while a branch in
`Reader` for `io` would put lexical knowledge into core code.

The earlier `dehinc` compression entry had the same difficulty in another form: `[[compression]]`
was offered only when nothing else scanned the line, so it could not compete with a plausible but
wrong reading, and it was retired once intervocalic-`h` synizesis made the monosyllable a general
priced licence.

## Options considered

1. **Replace the form's readings in `exceptions.toml`.** Rejected. A `[[reading]]` replaces all
   readings for the form and cannot distinguish the refrain from the ordinary interjections.
2. **Add an `io` special case to `Reader`.** Rejected. Lexical licences belong in knowledge data,
   not in analysis code.
3. **Add a general licensed-scansion section in `exceptions.toml`, offered beside ordinary
   readings at a profile price.** Accepted.

## Ruling

`knowledge/exceptions.toml` carries a `[[licence]]` table whose entries name the word, its
syllables and weights, the profile price key, and the source. `lattice.load_licences` loads and
validates the table, and `Reader.options` offers each matching entry as an alternative at its
profile price rather than replacing the ordinary readings. The price comes from the profile's
existing price table, so the same entry is cheap in a profile that licenses the poetic usage and
effectively unavailable elsewhere.

The first entry licenses `io` as the single heavy syllable `jo` at `synizesis_cost`, supported by
the 22 initial `Io` tokens of the Catullus 61 refrain; the ordinary interjection stays two syllables
in the other scanned occurrences.

## Consequences

- Licensed scansions remain a short, human-readable list of sourced poetic exceptions, separate
  from `[[reading]]` and from the desperate-only `[[compression]]` hook.
- The reader records a licensed option in the line's `licences` field, so its use is countable.
- The entry is priced through the existing profile table; no new price is introduced.
