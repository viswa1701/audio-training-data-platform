"""Command line interface for curation and snapshot verification."""
import argparse
import json

from .core import Policy, curate_python, load_manifest
from .release import publish, verify


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("curate")
    run.add_argument("--manifest", required=True)
    run.add_argument("--audio-root", required=True)
    run.add_argument("--config", required=True)
    run.add_argument("--output", required=True)
    run.add_argument("--engine", choices=("python", "spark"), default="python")
    run.add_argument("--master", default="local[2]")
    run.add_argument("--partitions", type=int, default=4)
    check = commands.add_parser("verify")
    check.add_argument("snapshot")
    args = parser.parse_args(argv)
    if args.command == "verify":
        print(json.dumps(verify(args.snapshot), indent=2))
        return 0
    rows = load_manifest(args.manifest)
    policy = Policy.load(args.config)
    if args.engine == "spark":
        from pyspark.sql import SparkSession
        from .spark_backend import curate_spark
        spark = SparkSession.builder.master(args.master).appName("audio-curation").getOrCreate()
        try:
            records = curate_spark(rows, args.audio_root, policy, spark, args.partitions)
        finally:
            spark.stop()
    else:
        records = curate_python(rows, args.audio_root, policy)
    path, summary = publish(records, args.audio_root, args.output, policy)
    print(json.dumps(dict(summary, snapshot=str(path)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
