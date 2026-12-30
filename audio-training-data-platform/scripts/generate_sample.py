#!/usr/bin/env python3
"""Generate deterministic, non-musical synthetic audio test fixtures.

These are amplitude-shaped noise bursts, NOT spoken words or usable training speech.
No external data or models are downloaded.
"""
import argparse
import json
import random
import struct
import wave
from pathlib import Path
import shutil


def write_wav(path, seed, rate=16000, seconds=1.0, mode="normal"):
    rng = random.Random(seed)
    samples = []
    for i in range(int(rate * seconds)):
        if mode == "silence":
            sample = 0
        elif mode == "clip":
            sample = 32767 if i % 2 else -32768
        else:
            phase = i % 4000
            envelope = max(0, 1000 - abs(phase - 1000)) / 1000
            sample = int(rng.randint(-16000, 16000) * envelope)
        samples.append(sample)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def generate(root):
    root = Path(root)
    audio = root / "audio"
    audio.mkdir(parents=True, exist_ok=True)
    rows = []
    def row(record, stem, speaker, text="SYNTHETIC PLACEHOLDER — no speech", license="CC0-1.0"):
        rows.append(dict(record_id=record, audio_path=f"audio/{stem}.wav",
                         speaker_id=speaker, text=text, language="en", license=license))
    for i in range(12):
        stem = f"valid_{i:02d}"
        write_wav(audio / f"{stem}.wav", i)
        row(stem, stem, f"synthetic_speaker_{i:02d}")
    shutil.copyfile(audio / "valid_00.wav", audio / "duplicate.wav")
    row("z_duplicate", "duplicate", "synthetic_speaker_00")
    write_wav(audio / "conflict.wav", 99)
    shutil.copyfile(audio / "conflict.wav", audio / "conflict_copy.wav")
    row("conflict_a", "conflict", "speaker_a", "placeholder A")
    row("conflict_b", "conflict_copy", "speaker_b", "placeholder B")
    for stem, options in [
        ("silence", {"mode":"silence"}), ("clipped", {"mode":"clip"}),
        ("too_short", {"seconds":0.1}), ("wrong_rate", {"rate":8000}),
        ("restricted", {}),
    ]:
        write_wav(audio / f"{stem}.wav", 42, **options)
        row(stem, stem, "quality_fixture", license="UNKNOWN" if stem=="restricted" else "CC0-1.0")
    (audio / "corrupt.wav").write_bytes(b"not a WAV file")
    row("corrupt", "corrupt", "quality_fixture")
    row("missing", "missing", "quality_fixture")
    (root / "manifest.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="data/sample")
    args = parser.parse_args()
    print(f"Generated {len(generate(args.output))} records in {args.output}")
