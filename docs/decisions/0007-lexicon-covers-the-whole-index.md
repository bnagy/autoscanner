# 0007 — The lexicon artefact covers the whole index

**Status:** accepted · **Date:** 2026-12-01 · **Decided by:** project lead · **Supersedes:** the
corpus-restricted build of M2 note §4

## Context

The M2 note built the lexicon for the corpus vocabulary so that the gate would be cheap, and left open
whether scanning text the corpus never contained should use an artefact built without `--vocabulary`
or a read-only lookup over the index. The restricted build cannot answer for a text outside the corpus
at all, and the gate it made cheap is run four times a session.

## Options considered

1. **Keep the corpus-restricted build.** Rejected. It is a measurement convenience that cannot be used
   for the product, and its inputs have to be regenerated and digested on every run.
2. **Build the whole index into an artefact.** Accepted. The analysis path stays pure, the artefact is
   recorded by digest like any other, and disk is cheap.
3. **Query the index read-only per word at scan time.** Rejected for now. It cannot go stale, but it
   puts I/O inside the analysis path that M2 note §4 forbids, and the M3 decoder would inherit it.

## Ruling

The lexicon artefact is built over every key either source knows: the index's 2,770,939 forms and
Lewis & Short's headwords. `build-lexicon` omits `--vocabulary` for a full build, and the
corpus-restricted build is retired.

## Consequences

- The full artefact, built 2026-12-01, holds 1,095,088 keys and 2,089,944 readings in 499,927,377
  bytes, sha256 `a5c0b109b19456521381bd37b5ad5b54101f23c97cbcf8eb50261ef943ab92f5`. It takes about a
  minute to build.
- The gate is re-measured against it, and the figures in M2 note §10 are the full-index ones.
- A full build must union the two sources: taking only the index's keys drops 1,001 Lewis & Short
  headwords the index does not hold, and the held-out hit rate falls by 0.3 points when it does.
- The morphology artefact is built over the corpus vocabulary for the gate, which is now the only
  place a restricted vocabulary is still used.
