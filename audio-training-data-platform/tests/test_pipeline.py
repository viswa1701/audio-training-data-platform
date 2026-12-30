import json
import shutil
import tempfile
import unittest
from pathlib import Path

from audio_pipeline.core import (Policy, curate_python, inspect_record, load_manifest,
                                 split_for)
from audio_pipeline.release import publish, verify

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/sample"


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy()
        self.rows = load_manifest(SAMPLE / "manifest.jsonl")

    def test_quality_and_metadata(self):
        records = {r["record_id"]: r for r in curate_python(self.rows, SAMPLE, self.policy)}
        good = records["valid_00"]
        self.assertEqual([], good["reasons"])
        self.assertEqual(16000, good["sample_rate"])
        self.assertEqual(1.0, good["duration_s"])
        self.assertEqual(16, good["bits_per_sample"])
        self.assertEqual(64, len(good["pcm_sha256"]))
        for record, reason in [
            ("silence", "low_signal_level"), ("clipped", "excessive_clipping"),
            ("too_short", "duration_out_of_range"), ("wrong_rate", "unexpected_sample_rate"),
            ("restricted", "license_not_allowlisted"), ("corrupt", "unreadable_audio"),
            ("missing", "missing_audio"), ("z_duplicate", "duplicate_audio"),
            ("conflict_a", "conflicting_duplicate_labels"),
            ("conflict_b", "conflicting_duplicate_labels")
        ]:
            self.assertIn(reason, records[record]["reasons"])
        self.assertEqual("valid_00", records["z_duplicate"]["duplicate_of"])
        self.assertEqual(12, sum(not r["reasons"] for r in records.values()))

    def test_order_independent(self):
        self.assertEqual(curate_python(self.rows, SAMPLE, self.policy),
                         curate_python(list(reversed(self.rows)), SAMPLE, self.policy))

    def test_speaker_split(self):
        row = dict(self.rows[1], record_id="other_utterance",
                   speaker_id=self.rows[0]["speaker_id"])
        rows = [self.rows[0], row]
        result = curate_python(rows, SAMPLE, self.policy)
        self.assertEqual(result[0]["split"], result[1]["split"])
        self.assertEqual(split_for(row["speaker_id"], self.policy), result[0]["split"])

    def test_unsafe_path(self):
        row = dict(self.rows[0], audio_path="../secret.wav")
        self.assertEqual(["unsafe_path"], inspect_record(row, SAMPLE, self.policy)["reasons"])
        row["audio_path"] = "/etc/passwd"
        self.assertEqual(["unsafe_path"], inspect_record(row, SAMPLE, self.policy)["reasons"])

    def test_size_limit(self):
        rec = inspect_record(self.rows[0], SAMPLE, Policy(max_file_bytes=100))
        self.assertEqual(["file_too_large"], rec["reasons"])

    def test_manifest_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "manifest.jsonl"
            line = json.dumps(self.rows[0]) + "\n"
            path.write_text(line * 2)
            with self.assertRaisesRegex(ValueError, "Duplicate record_id"):
                load_manifest(path)

    def test_versioning_and_integrity(self):
        with tempfile.TemporaryDirectory() as work:
            records = curate_python(self.rows, SAMPLE, self.policy)
            first, summary = publish(records, SAMPLE, work, self.policy)
            second, _ = publish(list(reversed(records)), SAMPLE, work, self.policy)
            self.assertEqual(first, second)
            self.assertEqual(summary, verify(first))
            self.assertEqual(12, summary["accepted_records"])
            changed = Policy(split_seed="new-seed")
            new, _ = publish(curate_python(self.rows, SAMPLE, changed), SAMPLE, work, changed)
            self.assertNotEqual(first, new)
            asset = next((first / "audio").iterdir())
            asset.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "Asset checksum mismatch"):
                verify(first)

    def test_source_changed_before_publication(self):
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "input"
            shutil.copytree(SAMPLE, source)
            records = curate_python(self.rows, source, self.policy)
            (source / "audio/valid_00.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Source changed"):
                publish(records, source, Path(work) / "output", self.policy)
            self.assertEqual([], list((Path(work) / "output").iterdir()))

    def test_metadata_and_manifest_tampering(self):
        with tempfile.TemporaryDirectory() as work:
            snapshot, _ = publish(curate_python(self.rows, SAMPLE, self.policy),
                                  SAMPLE, work, self.policy)
            metadata = snapshot / "dataset.json"
            original = metadata.read_bytes()
            meta = json.loads(original)
            meta["accepted_records"] = 999
            metadata.write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, "Dataset metrics mismatch"):
                verify(snapshot)
            metadata.write_bytes(original)
            with (snapshot / "accepted.jsonl").open("ab") as handle:
                handle.write(b" ")
            with self.assertRaisesRegex(ValueError, "Manifest checksum mismatch"):
                verify(snapshot)

    def test_pcm_hash_ignores_container_trailing_metadata(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            original = (SAMPLE / self.rows[0]["audio_path"]).read_bytes()
            (root / "one.wav").write_bytes(original)
            (root / "two.wav").write_bytes(original + b"JUNK\x04\x00\x00\x00test")
            result = [inspect_record(dict(self.rows[0], audio_path=name), root, self.policy)
                      for name in ["one.wav", "two.wav"]]
            self.assertNotEqual(result[0]["file_sha256"], result[1]["file_sha256"])
            self.assertEqual(result[0]["pcm_sha256"], result[1]["pcm_sha256"])

    def test_invalid_policy(self):
        with self.assertRaises(ValueError):
            Policy(train_percent=95, validation_percent=10)


if __name__ == "__main__":
    unittest.main()
