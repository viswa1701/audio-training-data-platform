# Validation evidence

Local validation performed 30 December 2026 using Python 3.12.16, PySpark 3.5.10, OpenJDK 21.0.13 and Spark local[2]. The GitHub workflow additionally targets Python 3.10/3.11/3.12 and Java 17; those hosted CI runs will occur only after the repository is pushed.

| Check | Observed outcome |
| --- | --- |
| Python package build/install | Passed |
| Unit/regression and Spark parity suite | 12 passed, 0 skipped |
| Python CLI curation | 22 inputs, 12 accepted, 10 rejected |
| Spark CLI curation | Same counts and same content-addressed version |
| Python vs Spark release comparison | All files byte-for-byte identical |
| Snapshot integrity verification | Passed for both engines |
| Negative tests | Path traversal, size limits, invalid policy, duplicate record IDs, tampered metadata/manifest/assets, changed source all handled |

The sample release ID is:
`e96d26df70dd47b3d26659143c8bed48dd07c9f71d18ee41c8205f01ae0efdc5`

The observed metrics and release hashes are in [example-dataset-summary.json](example-dataset-summary.json). Spark emitted non-fatal environment warnings about native Hadoop libraries and an unclosed socket ResourceWarning in the test runtime. No tests failed. CI status is not claimed until the hosted GitHub workflow is run.

All results reflect synthetic fixtures and a local runtime. No production performance, data rights verification, model quality or external cluster validation is claimed.
