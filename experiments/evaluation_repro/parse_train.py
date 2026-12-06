"""Optional pretrained POS and dependency features for local Train texts."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from run import ROOT, load_train_dev_pairs


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--derived", type=Path, required=True)
    args = parser.parse_args()
    import spacy

    derived = args.derived
    pairs, _ = load_train_dev_pairs(derived / "cohort_train_dev.csv", derived / "corpus_train_dev.jsonl")
    texts = list(dict.fromkeys(t for p in pairs if p.split == "train" for t in (p.original, p.few_shot)))
    nlp = spacy.load("en_core_web_trf", disable=["ner", "lemmatizer"])
    tags = ("ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM", "PART",
            "PRON", "PROPN", "PUNCT", "SCONJ", "SYM", "VERB", "X")
    deps = tuple(nlp.get_pipe("parser").labels)
    cache = {}
    for text, doc in zip(texts, nlp.pipe(texts, batch_size=4), strict=True):
        tokens = [t for t in doc if not t.is_space]
        n = max(len(tokens), 1)
        by_pos, by_dep = Counter(t.pos_ for t in tokens), Counter(t.dep_ for t in tokens)
        cache[fingerprint(text)] = {"pos": [by_pos[t] / n for t in tags],
                                    "dependency": [by_dep[t] / n for t in deps]}
        if len(cache) % 32 == 0:
            print(f"Parsed {len(cache)} / {len(texts)}", flush=True)
    dest = ROOT / "local/evaluation/syntax.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"model": nlp.meta["version"], "spacy": spacy.__version__, "features": cache}),
                    encoding="utf-8")


if __name__ == "__main__":
    main()
