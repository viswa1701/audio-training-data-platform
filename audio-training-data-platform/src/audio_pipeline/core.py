"""Portable extraction, validation, deterministic deduplication and split policy."""
from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import struct
import wave
from array import array
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


def canonical(value):
    """Stable UTF-8 serialization used for identities and manifests."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Policy:
    sample_rate: int = 16000
    min_duration_s: float = 0.5
    max_duration_s: float = 15.0
    min_rms_dbfs: float = -45.0
    max_clipping_ratio: float = 0.01
    max_file_bytes: int = 2_000_000
    split_seed: str = "audio-portfolio-v1"
    train_percent: int = 80
    validation_percent: int = 10

    def __post_init__(self):
        if self.sample_rate <= 0 or self.max_file_bytes <= 44:
            raise ValueError("Invalid sample rate or file size limit")
        if not 0 < self.min_duration_s <= self.max_duration_s:
            raise ValueError("Invalid duration bounds")
        if not -120 <= self.min_rms_dbfs <= 0 or not 0 <= self.max_clipping_ratio <= 1:
            raise ValueError("Invalid quality thresholds")
        if not (0 < self.train_percent < 100 and 0 < self.validation_percent
                and self.train_percent + self.validation_percent < 100):
            raise ValueError("Train, validation and test percentages must be positive")

    @classmethod
    def load(cls, path):
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))


INPUT_FIELDS = ("record_id", "audio_path", "speaker_id", "text", "language", "license")


def load_manifest(path):
    rows, ids = [], set()
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or set(row) != set(INPUT_FIELDS):
            raise ValueError(f"Line {line_no}: expected fields {INPUT_FIELDS}")
        if any(not isinstance(row[k], str) or not row[k].strip() for k in INPUT_FIELDS):
            raise ValueError(f"Line {line_no}: all fields must be non-empty strings")
        if row["record_id"] in ids:
            raise ValueError(f"Duplicate record_id at line {line_no}")
        ids.add(row["record_id"])
        rows.append(row)
    if not rows:
        raise ValueError("Manifest is empty")
    return rows


def resolve_audio(root, name):
    root = Path(root).resolve()
    path = Path(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("unsafe_path")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("unsafe_path")
    return resolved


def split_for(speaker_id, policy):
    bucket = int(sha256(canonical([policy.split_seed, speaker_id]))[:16], 16) % 100
    if bucket < policy.train_percent:
        return "train"
    if bucket < policy.train_percent + policy.validation_percent:
        return "validation"
    return "test"


def inspect_record(row, root, policy):
    """Read bounded, uncompressed PCM16 WAV data. Rejections are auditable."""
    rec = dict(row, file_sha256=None, pcm_sha256=None, duration_s=None, sample_rate=None,
               channels=None, bits_per_sample=None, rms_dbfs=None, clipping_ratio=None,
               split=None, reasons=[], duplicate_of=None, asset_path=None)
    try:
        path = resolve_audio(root, row["audio_path"])
        with path.open("rb") as handle:
            data = handle.read(policy.max_file_bytes + 1)
        if len(data) > policy.max_file_bytes:
            rec["reasons"] = ["file_too_large"]
            return rec
        rec["file_sha256"] = sha256(data)
        with wave.open(io.BytesIO(data), "rb") as wav:
            channels, width, rate, count = (wav.getnchannels(), wav.getsampwidth(),
                                            wav.getframerate(), wav.getnframes())
            rec.update(channels=channels, bits_per_sample=width * 8, sample_rate=rate,
                       duration_s=round(count / rate, 6))
            if wav.getcomptype() != "NONE" or channels != 1 or width != 2:
                rec["reasons"] = ["unsupported_audio_format"]
                return rec
            pcm = wav.readframes(count)
            if len(pcm) != count * channels * width:
                rec["reasons"] = ["truncated_audio"]
                return rec
        if not count:
            rec["reasons"] = ["empty_audio"]
            return rec
        rec["pcm_sha256"] = sha256(canonical([channels, width, rate]) + b"\0" + pcm)
        samples = array("h")
        samples.frombytes(pcm)
        if sys.byteorder != "little":
            samples.byteswap()
        rms = math.sqrt(sum(s*s for s in samples) / len(samples)) / 32768
        clipping = sum(abs(s) >= 32767 for s in samples) / len(samples)
        rec.update(rms_dbfs=round(20 * math.log10(rms), 6) if rms else -120.0,
                   clipping_ratio=round(clipping, 8))
        checks = [
            (rate != policy.sample_rate, "unexpected_sample_rate"),
            (not policy.min_duration_s <= count / rate <= policy.max_duration_s,
             "duration_out_of_range"),
            (rec["rms_dbfs"] < policy.min_rms_dbfs, "low_signal_level"),
            (clipping > policy.max_clipping_ratio, "excessive_clipping"),
            (row["license"] != "CC0-1.0", "license_not_allowlisted"),
        ]
        rec["reasons"] = [reason for failed, reason in checks if failed]
    except ValueError as exc:
        rec["reasons"] = ["unsafe_path" if str(exc) == "unsafe_path" else "invalid_audio"]
    except FileNotFoundError:
        rec["reasons"] = ["missing_audio"]
    except (wave.Error, EOFError, OSError, ZeroDivisionError, struct.error, OverflowError):
        rec["reasons"] = ["unreadable_audio"]
    return rec


def label_key(row):
    return canonical([row["speaker_id"], row["text"], row["language"], row["license"]]).decode()


def finalize_unique(rec, policy):
    rec["split"] = split_for(rec["speaker_id"], policy)
    rec["asset_path"] = f"audio/{rec['file_sha256']}.wav"
    return rec


def deduplicate(records, policy):
    groups = defaultdict(list)
    out = []
    for rec in records:
        if rec["reasons"]:
            out.append(rec)
        else:
            groups[rec["pcm_sha256"]].append(rec)
    for group in groups.values():
        group.sort(key=lambda r: r["record_id"])
        if len({label_key(r) for r in group}) > 1:
            for rec in group:
                rec["reasons"] = ["conflicting_duplicate_labels"]
                out.append(rec)
        else:
            winner = group[0]
            out.append(finalize_unique(winner, policy))
            for rec in group[1:]:
                rec["reasons"] = ["duplicate_audio"]
                rec["duplicate_of"] = winner["record_id"]
                out.append(rec)
    return sorted(out, key=lambda r: r["record_id"])


def curate_python(rows, root, policy):
    return deduplicate((inspect_record(r, root, policy) for r in rows), policy)
