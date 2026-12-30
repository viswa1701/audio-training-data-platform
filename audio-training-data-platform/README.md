# Audio Training Data Platform

**A research-oriented data engineering portfolio project** · Python · PySpark · reproducible datasets

A lightweight reference implementation for turning heterogeneous audio manifests into a deterministic, auditable dataset release. The project focuses on the infrastructure that researchers need before training: reliable metadata, quality gates, global deduplication, speaker-disjoint splits and immutable dataset identities.

This is an independent portfolio demonstration, not an ElevenLabs product or a representation of its internal architecture. The bundled signals are synthetic test fixtures, not speech or model-training data.

## Demonstrated results

Run against the included adversarial fixture dataset:

| Metric | Observed result |
| --- | ---: |
| Input records | 22 |
| Accepted records | 12 |
| Quarantined records | 10 |
| Accepted audio duration | 12 seconds |
| Train / validation / test | 9 / 1 / 2 |
| Exact duplicate removed | 1 |
| Conflicting duplicate labels quarantined | 2 |

These results demonstrate functional behaviour on tiny fixtures, not production throughput, speech quality or model accuracy. See [validation notes](docs/validation.md) for the test status.

## Architecture

```mermaid
flowchart LR
    A["Raw WAV files + JSONL manifest"] --> B["Validate manifest + inspect PCM"]
    P["Versioned quality policy"] --> B
    B --> C{"Quality and license gates"}
    C -->|Fail| Q["Quarantine manifest"]
    C -->|Pass| D["Global PCM fingerprint grouping"]
    D -->|Duplicate or label conflict| Q
    D -->|Unique| S["Deterministic speaker split"]
    S --> M["Accepted manifest + WAV assets"]
    Q --> V["Content-addressed release"]
    M --> V
    V --> R["Research / evaluation consumer"]
```

The Python and Spark paths share the same inspection and deduplication logic. A release is deterministic regardless of input ordering. Full design, data contracts and scale trade-offs are in [architecture documentation](docs/architecture.md).

## Quick start (Python)

Requires Python 3.10+; the base pipeline uses only the standard library.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
python -m unittest discover -s tests -v

audio-curate curate --manifest data/sample/manifest.jsonl --audio-root data/sample --config configs/quality.json --output artifacts
```

The command prints the dataset ID, snapshot location and processing metrics. To verify a release, copy the printed snapshot directory into the following command:

```bash
audio-curate verify artifacts/e96d26df70dd47b3d26659143c8bed48dd07c9f71d18ee41c8205f01ae0efdc5
```

The sample dataset is already included. Regenerate it without downloading anything:

```bash
python scripts/generate_sample.py --output data/sample
```

Alternatively, run directly from source without installing the package on Linux/macOS: `PYTHONPATH=src python -m audio_pipeline.cli --help`.

## Run using PySpark

Requires Python 3.10–3.11 recommended and Java 17 for the pinned Spark 3.5 series:

```bash
python -m pip install '.[spark]'
audio-curate curate --engine spark --master 'local[2]' --partitions 4 --manifest data/sample/manifest.jsonl --audio-root data/sample --config configs/quality.json --output artifacts
python -m unittest discover -s tests -v
```

The Spark job parallelises WAV inspection and shuffles valid records by PCM fingerprint to deduplicate globally. It uses the same policy, labels and canonical serializer as Python. The parity test asserts identical result records regardless of input order and partitioning.

For this reference implementation, workers must see the same POSIX filesystem paths. The manifest is read on the driver, group members are materialised per fingerprint and the curated rows are collected for publication. These are explicit demo-scale constraints, not a claim of petabyte-scale operation.

## Dataset release

```text
artifacts/
└── <sha256-dataset-version>/
    ├── dataset.json       # policy, checksums, metrics, schema/pipeline versions
    ├── accepted.jsonl     # stable order, audio metadata, split and asset pointer
    ├── rejected.jsonl     # reason codes and duplicate lineage
    └── audio/
        └── <file-sha256>.wav
```

A consumer can read the accepted manifest, filter by split and resolve each `asset_path` relative to the release directory. Quarantined records never appear in the accepted manifest. Every accepted audio file is copied into the release and verified against its SHA-256 checksum; source changes during publication fail the run. An existing valid content ID is reused rather than overwritten.

The release ID hashes the canonical descriptor (policy, pipeline/schema version and both manifest hashes). It identifies the **curated outcome**, not a complete raw landing-zone inventory. Different rejected oversized or missing input bytes may yield the same outcome.

## Data quality and governance

- **Format and signal checks:** mono PCM16 WAV, 16 kHz, duration, RMS level, clipping, bounded reads.
- **Fingerprinting:** SHA-256 of raw file bytes for integrity; SHA-256 of format metadata + decoded PCM for exact audio content deduplication.
- **Label conflicts:** quarantine every eligible record in an exact-audio group if labels disagree; otherwise retain the lexicographically smallest record ID.
- **Leakage prevention:** hash the speaker identity with a stable split seed; all accepted clips for a known speaker remain in one split.
- **Provenance:** input record ID, source path, declared licence, speaker and label, exact policy and rejection reason retained.
- **Licence policy:** this demo allowlists declared CC0-1.0 only. In practice, verify actual permissions, consent and provenance externally; a manifest value alone is not evidence of rights.

No resampling, transcription alignment, speaker identification, near-duplicate detection or model training is performed. A production system would add those capabilities through versioned stages instead of silently accepting unsuitable inputs. See the [dataset card](data/sample/DATASET_CARD.md).

## Repository layout

| Path | Purpose |
| --- | --- |
| `src/audio_pipeline/core.py` | Data contract, extraction, rules, hashing, dedup and splits |
| `src/audio_pipeline/spark_backend.py` | Distributed PySpark execution |
| `src/audio_pipeline/release.py` | Snapshot publication and integrity verification |
| `src/audio_pipeline/cli.py` | CLI |
| `configs/quality.json` | Configurable policy |
| `scripts/generate_sample.py` | Deterministic synthetic fixture generator |
| `data/sample/` | Included manifest, test signals and dataset card |
| `tests/` | Unit, regression and Spark parity tests |
| `.github/workflows/ci.yml` | Python matrix and Java/Spark CI |
| `docs/` | Architecture, validation, and interview discussion |

## Production evolution

At higher scale, use object storage for immutable raw audio, distributed metadata tables (Parquet or Delta), checkpointed incremental stages, idempotent orchestration and partitioned snapshot manifests. Replace driver collection and per-fingerprint materialisation with distributed window/aggregation logic, handle skew and use a transactional metadata catalog for release publication. Monitor accepted audio hours, reject rates by source, throughput, resource cost, duplicate ratio and speaker/language coverage; use independent evaluation to quantify quality and model outcomes.

See [architecture and decisions](docs/architecture.md) for a fuller production migration path.

## Licence

Code is offered under the MIT licence. The included generated signals are dedicated to the public domain under CC0 1.0; licence fields in the manifest are simulated governance metadata.

## Publish this portfolio to GitHub

Create an empty public repository named `audio-training-data-platform` (do not initialise it with a README if using these commands). From the extracted project folder:

```bash
git init
git add .
git commit -m "Add reproducible audio dataset curation platform"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/audio-training-data-platform.git
git push -u origin main
```

Replace `YOUR_USERNAME`, authenticate through your own GitHub account and review the Actions results. Pin the repository to your profile. Before presenting it, understand the implementation and make your own improvements; it is an AI-assisted portfolio scaffold, not a record of previous employment or production deployments.
