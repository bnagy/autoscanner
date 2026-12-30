# 0020 — Collatinus weight readings have a canonical order

**Status:** accepted · **Date:** 2026-12-30 · **Decided by:** project lead

## Context

`collatinus-lookup` emits its `analyses` in a process-dependent order. Equal-cost weight
readings such as `inmerentis`'s long accusative-plural and short genitive-singular forms could
therefore change order between scans, so a line's tie-break could flip on a rescan.

## Ruling

`readings_from_lookup` sorts its weight readings by lemma, part of speech, weight values (heavy
before light) and tags, and sorts merged tags. The external process's analysis order no longer
reaches the reader.

## Consequences

- Rescans of the same corpus are byte-stable for the same code and lexicon.
- The nominative preference remains a separate, higher-level tie-break and still moves a
  nominative short-final reading ahead of its equal-cost counterpart.
