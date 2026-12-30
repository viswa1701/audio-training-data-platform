# Synthetic audio fixture dataset

## Purpose

This tiny fixture dataset exercises ingestion, metadata extraction, validation, deduplication and versioning. It is not intended for speech recognition, text-to-speech or model training. All normal audio comprises deterministic amplitude-shaped noise bursts; no human voice, identifiable speaker, music or protected recordings are present.

## Composition

22 manifest entries: 12 quality-passing unique records, one exact duplicate, two exact-audio records with conflicting labels, and seven records intentionally rejected for silence, clipping, duration, sample rate, mocked restriction, corrupt audio or missing audio. The missing record deliberately has no file. Speaker identifiers and transcript placeholders are invented; they are not actual speaker identities or audio transcriptions.

## Generation and rights

Run `python scripts/generate_sample.py --output data/sample` to regenerate the manifest and assets. Fixed pseudo-random seeds generate identical PCM bytes for the normal fixtures on a compatible Python runtime. The generated waveforms are dedicated to the public domain under CC0 1.0 (https://creativecommons.org/publicdomain/zero/1.0/). A mocked UNKNOWN licence value intentionally exercises the policy gate; it does not indicate an externally licensed recording.

## Limitations

The fixture distribution is not representative of real audio, languages, accents, speakers or signal conditions. A passing gate does not imply usable speech. Metrics cannot establish fairness, model quality, throughput, production readiness or legal clearance of real data.
