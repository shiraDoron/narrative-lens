"""Inventory uncommitted paths without opening possible corpus or annotation data."""
import argparse
import csv
import hashlib
import subprocess
from pathlib import Path


def git_paths(root: Path, *args: str) -> list[str]:
    output = subprocess.check_output(
        ["git", "-C", str(root), "-c", "core.quotepath=false", *args, "-z"]
    )
    return [p.decode("utf-8") for p in output.split(b"\0") if p]


def classify(path: str) -> str:
    name = path.lower()
    if "test" in name:
        return "test_named_uninspected"
    if any(term in name for term in ("key", "blind", "review", "corpus", "rewrite", "prediction")):
        return "possible_private_data_review_required"
    if name.endswith(".py"):
        return "research_code_review_required"
    if name.endswith(".md"):
        return "documentation_review_required"
    if name.endswith((".json", ".csv", ".tsv", ".jsonl", ".gz", ".zip")):
        return "data_or_results_review_required"
    if name.endswith((".log", ".png")):
        return "runtime_or_figure_review_required"
    return "unclassified_review_required"


def normalized(data: bytes) -> bytes:
    return data.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n")


def inventory(root: Path, integration: Path | None = None) -> list[dict[str, str]]:
    untracked = set(git_paths(root, "ls-files", "--others", "--exclude-standard"))
    modified = set(git_paths(root, "diff", "--name-only"))
    modified.update(git_paths(root, "diff", "--cached", "--name-only"))
    records = []
    for path in sorted(untracked | modified):
        source = root.joinpath(*path.split("/"))
        category = classify(path)
        digest = "unknown"
        comparison = "not_compared_sensitive_or_test"
        # Do not read datasets, reviews, archives or files with Test in their path.
        if category in {"research_code_review_required", "documentation_review_required"} and source.is_file():
            content = source.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if integration is None:
                comparison = "integration_not_supplied"
            else:
                target = integration.joinpath(*path.split("/"))
                if not target.is_file():
                    comparison = "absent_at_integration_path"
                else:
                    integrated = target.read_bytes()
                    comparison = ("byte_identical" if content == integrated else
                                  "utf8_bom_line_endings_only" if normalized(content) == normalized(integrated)
                                  else "different_content")
        records.append({
            "source_worktree": "final_project",
            "relative_path": path,
            "git_state": "untracked" if path in untracked else "modified",
            "category": category,
            "version": "working-tree snapshot; not committed",
            "sha256": digest,
            "integration_comparison": comparison,
            "publication": "not reviewed; do not publish automatically",
        })
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--integration", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = inventory(args.source, args.integration)
    if not rows:
        raise ValueError("No uncommitted paths found; check the specified worktree")
    with args.output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Recorded {len(rows)} paths; no data or review file contents were read.")


if __name__ == "__main__":
    main()
