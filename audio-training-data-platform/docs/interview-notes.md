# Interview walkthrough

Use this as a review and explanation guide, not as a claim of commercial deployment or prior employer work.

## Five-minute walkthrough

1. **Problem** — researchers need trustworthy, repeatable datasets; incomplete metadata and duplicate clips can compromise experiments.
2. **Design** — separate extraction and policy from global deduplication, deterministic splitting and release publication.
3. **Run** — execute the sample pipeline; inspect summary and rejected rows, then verify the release.
4. **Trade-offs** — exact PCM hashing is cheap and auditable but not semantic similarity; stable speaker splitting prioritises leakage control over exact proportions.
5. **Next iteration** — distributed columnar metadata, acoustic fingerprints, rights/consent validation, sharded loaders and telemetry.

## Questions to be prepared for

- Why hash decoded PCM instead of WAV bytes for deduplication?
- Why quarantine conflicting labels instead of picking an arbitrary winner?
- How would you avoid leakage when speaker identity is uncertain?
- How do you reproduce an experiment against a dataset version?
- How would you reduce Spark shuffle skew for common audio?
- What should happen when an upstream file changes partway through processing?
- How would you assess the data pipeline's impact on researcher productivity?

## Success measures

Track accepted hours, rejection distribution, duplicate ratio, reproducibility, time to publish, freshness, processing cost and downstream training/evaluation data failures. Measure actual model outcomes with controlled experiments rather than inferring them from a higher acceptance rate. This fixture run is a correctness demonstration only.

Before presenting this project, run both engines yourself, review the code, make improvements and be transparent about AI-assisted scaffolding if asked. Relate design choices to your own experience with Spark, Lakehouse architecture, reusable transformation patterns and data governance without disclosing client IP.
