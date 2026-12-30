.PHONY: sample test demo spark-demo
sample:
	python scripts/generate_sample.py
test:
	PYTHONPATH=src python -m unittest discover -s tests -v
demo:
	PYTHONPATH=src python -m audio_pipeline.cli curate --manifest data/sample/manifest.jsonl --audio-root data/sample --config configs/quality.json --output artifacts
spark-demo:
	PYTHONPATH=src python -m audio_pipeline.cli curate --engine spark --manifest data/sample/manifest.jsonl --audio-root data/sample --config configs/quality.json --output artifacts
