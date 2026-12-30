# Architecture and design decisions

## 1. Functional contract

**Input:** newline-delimited JSON with unique non-empty string identifiers. WAV assets must be under the supplied root. All six fields are required; malformed manifests fail before publication.

| Field | Meaning |
| --- | --- |
| record_id | Unique ingestion identifier |
| audio_path | Relative path under audio root (no traversal) |
| speaker_id | Stable pseudonymous identity supplied upstream |
| text | Associated transcript or fixture placeholder |
| language | Declared language tag |
| license | Declared machine-readable licence identifier |

**Output:** accepted and rejected rows retain input fields and extracted metadata. `reasons` is empty for accepted rows; rejected records have one or more reason codes. Metrics include duration (seconds), RMS dBFS, clipping ratio (0–1), sample rate (Hz), channel count and bit depth. Unavailable metadata uses JSON null. Accepted rows get `split` and `asset_path`; an ordinary duplicate references its winning `record_id` via `duplicate_of`.

## 2. Spark processing topology (implemented)

```mermaid
flowchart TB
    subgraph Driver
        M["Read manifest / validate IDs"]
        C["Collect sorted results"]
        W["Publish local release atomically"]
    end
    subgraph Workers
        E1["Partition 1: inspect WAV"]
        E2["Partition N: inspect WAV"]
        G["Shuffle by PCM SHA-256"]
        D["Group: reject conflicts or select canonical ID"]
    end
    F[("Shared POSIX audio root")] -.-> E1
    F -.-> E2
    M --> E1
    M --> E2
    E1 --> G
    E2 --> G
    G --> D
    D --> C
    C --> W
```

Workers inspect file bytes independently. Rejected records receive a unique shuffle key so they cannot interfere with eligible deduplication groups. The distributed and single-process modes share pure Python domain rules to minimise divergence. The Spark path uses RDD operations deliberately to support binary WAV parsing without requiring extra libraries. For production, a typed DataFrame approach is preferable for SQL optimisation and table persistence.

## 3. Dataset identity and publication

```mermaid
sequenceDiagram
    participant P as Pipeline
    participant S as Staging directory
    participant R as Release directory
    P->>P: Sort records by ID
    P->>P: Hash manifests + versioned policy
    P->>S: Copy and verify accepted WAV assets
    P->>S: Write manifests and dataset metadata
    P->>S: Verify manifest and asset checksums
    P->>R: Rename staging to content-addressed ID
    Note over P,R: Re-run verifies and reuses existing release
```

All manifest bytes use canonical JSON keys and stable record ordering. The descriptor binds the accepted/rejected manifests and quality configuration to a pipeline and schema version. Publication stages in the same output filesystem and atomically renames the directory. Failed staging is removed. This is local-filesystem semantics, not an object-store transaction. Update the pipeline version when curation logic changes.

Speaker splitting hashes a stable upstream speaker identifier. The target percentages are approximate over sufficiently many distinct speakers. No guarantee of stratification or exact proportions is made. Unknown or erroneous speaker identities can still leak across splits; require identity resolution before production evaluation.

Exact PCM dedup ignores WAV container differences when format and PCM are identical. It cannot identify resampled, compressed, cropped, shifted or acoustically similar content. Quality failures are excluded from dedup groups by design.

## 4. Production target (conceptual, not implemented)

```mermaid
flowchart LR
    A["Source connectors"] --> B[("Immutable object storage")]
    A --> L[("Rights / consent ledger")]
    B --> C["Distributed metadata extraction"]
    L --> C
    C --> D[("Raw metadata table")]
    D --> E["Quality + fingerprint + identity resolution"]
    E --> Q[("Quarantine Delta table")]
    E --> F[("Curated metadata table")]
    F --> V["Transactional dataset registry"]
    V --> T["Sharded training / eval loaders"]
    F --> O["Quality, cost and coverage telemetry"]
    Q --> O
```

| Concern | Portfolio implementation | Production direction |
| --- | --- | --- |
| Scale | Shared files, bounded reads, driver list | Object store, distributed manifest reads, partitioned columnar tables |
| Dedup | Exact PCM fingerprint and groupByKey | Distributed aggregate/window, streaming hash index, skew mitigation, acoustic near-dedup |
| Dataset version | Local content-addressed directory | Transactional registry, immutable shards, lineage to raw source versions |
| Incremental updates | Recompute from manifest | Checkpointed ingestion and affected fingerprint groups; deterministic split assignment |
| Quality | RMS, duration, format, clipping | VAD, noise/SNR, ASR alignment, language and speaker coverage, human review |
| Access | Local directory | Least-privilege service identities, encryption, consent and retention governance |
| Observability | Snapshot counters and reason codes | Run-level logs, freshness, error budgets, quality drift, latency and cost per accepted hour |
| Training | Portable manifest and audio | Sharded streaming loader with reproducible sampling, evaluation isolation |

## 5. Operational and security boundaries

- Validate manifest schema and unique IDs before processing; invalid WAVs are row-level rejections.
- Fail rather than publish when an accepted file changes during publication.
- Use immutable source storage in production to avoid time-of-check/time-of-use races.
- No network downloads, secret material or customer records are required.
- File size bounds reduce resource risk but are not a hardened untrusted-media sandbox.
- A declared licence is a policy input, not legal verification. Real audio requires source rights, consent, retention and privacy controls.
- No authentication or concurrent distributed writer coordination is implemented; use a catalog transaction or conditional object-store commits in production.
