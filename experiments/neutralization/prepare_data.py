"""Create Train/Development-only data files for the neutralization experiments.

Run once per machine. The combined corpus contains Test records; this step reads
it once, keeps only Train and Development records, and writes them under the
output directory (git-ignored ``local/``). Downstream commands use only these files.

Example:
    python experiments/neutralization/prepare_data.py --corpus <combined corpus.jsonl> --cohort <analysis_cohort.csv>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from neutralization.data.prepare import prepare_train_dev_corpus


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--corpus", required=True, type=Path, help="Combined corpus JSONL (contains Test).")
    parser.add_argument("--cohort", required=True, type=Path, help="Analysis cohort CSV (contains Test).")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("local") / "neutralization",
        help="Destination for Train/Development-only files (default: local/neutralization).",
    )
    args = parser.parse_args(argv)
    manifest = prepare_train_dev_corpus(args.corpus, args.cohort, args.output_dir)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
