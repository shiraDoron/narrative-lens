"""Reconcile known local artifact paths without opening their contents."""
import csv
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("source_worktree", "relative_path", "snapshot_category", "present_now",
          "current_git_state", "snapshot_comparison", "reviewed", "disposition",
          "destination", "experiment_id", "snapshot_sha256", "note")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def status_paths(worktree):
    raw = subprocess.check_output(
        ["git", "-C", str(worktree), "status", "--porcelain=v1", "-z", "--untracked-files=all"]
    )
    entries = raw.decode("utf-8").split("\0")
    result = {}
    for entry in filter(None, entries):
        state = entry[:2]
        if "R" in state or "C" in state:
            raise ValueError("Renamed or copied paths require explicit inventory review")
        result[entry[3:]] = state
    return result


def reconcile(snapshot, reviews, worktrees, statuses):
    checked = {(row["source_worktree"], row["relative_path"]): row for row in reviews}
    if len(checked) != len(reviews):
        raise ValueError("Duplicate artifact review paths")
    seen = set()
    result = []
    for row in snapshot:
        key = (row["source_worktree"], row["relative_path"])
        if key in seen or key[0] not in worktrees:
            raise ValueError("Duplicate snapshot path or unknown worktree")
        seen.add(key)
        review = checked.get(key)
        result.append({
            "source_worktree": key[0], "relative_path": key[1],
            "snapshot_category": row["category"],
            "present_now": "yes" if (worktrees[key[0]] / key[1]).is_file() else "no",
            "current_git_state": statuses[key[0]].get(key[1], "not_in_status"),
            "snapshot_comparison": row["integration_comparison"],
            "reviewed": review["content_reviewed"] if review else "no",
            "disposition": review["disposition"] if review else "not_individually_reviewed",
            "destination": review["duplicate_or_destination"] if review else "unknown",
            "experiment_id": review["experiment_id"] if review else "unknown",
            "snapshot_sha256": row["sha256"],
            "note": review["reason"] if review else "Snapshot only; not cleared for publication",
        })
    if not set(checked).issubset(seen):
        raise ValueError("Review references paths absent from the source snapshot")
    return result


def main():
    worktrees = {"final_project": ROOT.parent / "final_project"}
    snapshot = read_csv(ROOT / "docs" / "local_artifact_triage.csv")
    reviews = read_csv(ROOT / "docs" / "artifact_review_20261207.csv")
    rows = reconcile(snapshot, reviews, worktrees, {k: status_paths(v) for k, v in worktrees.items()})
    with (ROOT / "docs" / "local_artifact_current.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
