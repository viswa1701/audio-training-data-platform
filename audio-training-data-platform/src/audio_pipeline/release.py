"""Content-addressed, immutable local dataset snapshots."""
from __future__ import annotations

import json
import shutil
import tempfile
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .core import canonical, resolve_audio, sha256


def jsonl(rows):
    return b"".join(canonical(row) + b"\n" for row in rows)


def publish(records, root, output, policy):
    records = sorted(records, key=lambda r: r["record_id"])
    accepted = [r for r in records if not r["reasons"]]
    rejected = [r for r in records if r["reasons"]]
    accepted_bytes, rejected_bytes = jsonl(accepted), jsonl(rejected)
    descriptor = {
        "schema_version": 1, "pipeline_version": __version__, "policy": asdict(policy),
        "accepted_sha256": sha256(accepted_bytes), "rejected_sha256": sha256(rejected_bytes),
    }
    version = sha256(canonical(descriptor))
    summary = {
        "dataset_version": version, **descriptor,
        "input_records": len(records), "accepted_records": len(accepted),
        "rejected_records": len(rejected),
        "accepted_audio_seconds": round(sum(r["duration_s"] for r in accepted), 6),
        "splits": dict(sorted(Counter(r["split"] for r in accepted).items())),
        "rejection_reasons": dict(sorted(Counter(
            reason for r in rejected for reason in r["reasons"]).items())),
    }
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    destination = output / version
    if destination.exists():
        verify(destination)
        return destination, summary
    staging = Path(tempfile.mkdtemp(prefix=".staging-", dir=output))
    try:
        (staging / "audio").mkdir()
        for rec in accepted:
            source = resolve_audio(root, rec["audio_path"])
            target = staging / rec["asset_path"]
            with source.open("rb") as handle:
                data = handle.read(policy.max_file_bytes + 1)
            if sha256(data) != rec["file_sha256"]:
                raise ValueError(f"Source changed during publication: {rec['record_id']}")
            target.write_bytes(data)
        (staging / "accepted.jsonl").write_bytes(accepted_bytes)
        (staging / "rejected.jsonl").write_bytes(rejected_bytes)
        (staging / "dataset.json").write_bytes(canonical(summary) + b"\n")
        verify(staging, expected_version=version)
        try:
            staging.rename(destination)
        except OSError:
            if not destination.is_dir():
                raise
            verify(destination)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return destination, summary


def verify(directory, expected_version=None):
    directory = Path(directory)
    meta = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
    for key, filename in [("accepted_sha256", "accepted.jsonl"),
                          ("rejected_sha256", "rejected.jsonl")]:
        if sha256((directory / filename).read_bytes()) != meta[key]:
            raise ValueError(f"Manifest checksum mismatch: {filename}")
    descriptor = {k: meta[k] for k in ("schema_version", "pipeline_version", "policy",
                                        "accepted_sha256", "rejected_sha256")}
    version = sha256(canonical(descriptor))
    if meta["dataset_version"] != version or version != (expected_version or directory.name):
        raise ValueError("Dataset version mismatch")
    accepted = [json.loads(line) for line in
                (directory / "accepted.jsonl").read_text(encoding="utf-8").splitlines()]
    rejected = [json.loads(line) for line in
                (directory / "rejected.jsonl").read_text(encoding="utf-8").splitlines()]
    calculated = {
        "input_records": len(accepted) + len(rejected),
        "accepted_records": len(accepted), "rejected_records": len(rejected),
        "accepted_audio_seconds": round(sum(r["duration_s"] for r in accepted), 6),
        "splits": dict(Counter(r["split"] for r in accepted)),
        "rejection_reasons": dict(Counter(reason for r in rejected for reason in r["reasons"])),
    }
    if any(meta.get(key) != value for key, value in calculated.items()):
        raise ValueError("Dataset metrics mismatch")
    ids = [rec["record_id"] for rec in accepted + rejected]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate record ID in release")
    pcm_hashes = [rec["pcm_sha256"] for rec in accepted]
    if len(pcm_hashes) != len(set(pcm_hashes)):
        raise ValueError("Duplicate canonical audio in release")
    speaker_splits = {}
    for rec in accepted:
        if rec["reasons"] or rec["split"] not in {"train", "validation", "test"}:
            raise ValueError("Invalid accepted record")
        previous = speaker_splits.setdefault(rec["speaker_id"], rec["split"])
        if previous != rec["split"]:
            raise ValueError("Speaker leakage across splits")
        if rec["asset_path"] != f"audio/{rec['file_sha256']}.wav":
            raise ValueError("Invalid asset path")
        if sha256(resolve_audio(directory, rec["asset_path"]).read_bytes()) != rec["file_sha256"]:
            raise ValueError(f"Asset checksum mismatch: {rec['record_id']}")
    return meta
