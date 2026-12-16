# Publication copy provenance

The private recovery archive preserves frozen originals. `PUBLICATION_REDACTIONS.json` records each published copy's relative source path, original SHA-256, publication SHA-256, and redaction. Publication hashes identify different bytes and do not replace frozen research hashes. The published external case index deliberately points to unavailable private evidence; its local integrity checks must remain false.

The publication copy of `benchmarks/phase11b_live.py` binds the published, path-redacted V2 and V3 amendment documents by their publication hashes. Original amendments and hashes remain privately retained; this correction prevents a false hash failure in offline regression tests. No live provider evaluation was performed.
