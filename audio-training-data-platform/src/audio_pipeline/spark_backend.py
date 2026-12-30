"""Spark execution path: parallel WAV parsing, global content-hash grouping and splits."""
from pathlib import Path

from .core import deduplicate, inspect_record


def curate_spark(rows, root, policy, spark, partitions=4):
    """The manifest is driver-loaded for this demo; workers need shared POSIX audio access.

    Repartitioning by PCM hash is a shuffle; final collection is intentionally bounded
    to portfolio-scale manifests. Production should write distributed manifests directly.
    """
    if partitions < 1:
        raise ValueError("partitions must be positive")
    root = str(Path(root).resolve())
    sc = spark.sparkContext
    inspected = sc.parallelize(rows, partitions).map(
        lambda row: inspect_record(row, root, policy)
    )
    # Quality failures get a unique grouping key, good rows group globally by content.
    keyed = inspected.map(lambda r: (
        ("rejected", r["record_id"]) if r["reasons"] else ("pcm", r["pcm_sha256"]), r
    ))
    resolved = keyed.groupByKey(numPartitions=partitions).flatMap(
        lambda group: deduplicate(list(group[1]), policy)
    )
    return sorted(resolved.collect(), key=lambda r: r["record_id"])
