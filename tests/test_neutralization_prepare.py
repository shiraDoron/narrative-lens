import csv
import json

from neutralization.data.prepare import prepare_train_dev_corpus


def test_prepare_keeps_only_train_and_dev_records(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    records = [
        {"source_id": "a1", "split": "train", "source": "s-a1", "rewrite": "r-a1"},
        {"source_id": "v1", "split": "val", "source": "s-v1", "rewrite": "r-v1"},
        {"source_id": "t1", "split": "test", "source": "s-t1", "rewrite": "r-t1"},
    ]
    corpus.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")

    cohort = tmp_path / "cohort.csv"
    with cohort.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["row_id", "split"])
        writer.writeheader()
        writer.writerows(
            [{"row_id": "a1", "split": "train"}, {"row_id": "t1", "split": "test"}]
        )

    out = tmp_path / "local"
    manifest = prepare_train_dev_corpus(corpus, cohort, out)

    kept_ids = [
        json.loads(line)["source_id"]
        for line in (out / "corpus_train_dev.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert kept_ids == ["a1", "v1"]
    assert "t1" not in (out / "cohort_train_dev.csv").read_text(encoding="utf-8")
    assert manifest["corpus_records_dropped_by_split"] == {"test": 1}
    assert manifest["cohort_rows_kept"] == 1
