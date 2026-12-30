import importlib.util
import os
import unittest
from pathlib import Path

from audio_pipeline.core import Policy, curate_python, load_manifest
from audio_pipeline.spark_backend import curate_spark

ROOT = Path(__file__).resolve().parents[1] / "data/sample"


@unittest.skipUnless(importlib.util.find_spec("pyspark") is not None, "Install spark extra")
class SparkParityTests(unittest.TestCase):
    def test_python_and_spark_parity(self):
        from pyspark.sql import SparkSession
        os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
        spark = (SparkSession.builder.master("local[2]").appName("parity-test")
                 .config("spark.ui.enabled", "false").getOrCreate())
        try:
            rows = load_manifest(ROOT / "manifest.jsonl")
            policy = Policy()
            expected = curate_python(rows, ROOT, policy)
            actual = curate_spark(list(reversed(rows)), ROOT, policy, spark, partitions=3)
            self.assertEqual(expected, actual)
        finally:
            spark.stop()
