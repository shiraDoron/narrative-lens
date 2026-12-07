"""Check the saved local workbook, including unchanged historical annotations."""
import argparse
import json
from pathlib import Path

import openpyxl


def verify(source, output, matrix_path):
    orig = openpyxl.load_workbook(source)
    book = openpyxl.load_workbook(output)
    matrices = json.loads(matrix_path.read_text(encoding="utf-8"))
    kept = ("Narrative_Labels", "Preservation_OrigFewShot", "Evidence_Marking", "Review_Summary")
    for name in kept:
        old, new = orig[name], book[name]
        if (list(old.values) != list(new.values) or old.freeze_panes != new.freeze_panes
                or len(old.data_validations.dataValidation) != len(new.data_validations.dataValidation)):
            raise ValueError(f"Unrelated sheet changed: {name}")
    for name, key, count in (("Preservation_FixedTemplate", "pairs", 278),
                             ("FixedTemplate_Evidence", "evidence", 1807)):
        sheet = book[name]
        rows = list(sheet.values)
        if len(rows) != count + 1 or rows != list(map(tuple, matrices[key])):
            raise ValueError(f"Fixed Template export differs from verified matrix: {name}")
        if any(c.data_type == "f" for row in sheet for c in row):
            raise ValueError(f"Unexpected formula in audited annotations: {name}")
    if not book.calculation.iterate or book.calculation.calcMode != "autoNoTable":
        raise ValueError("Workbook calculation settings were not applied")
    print("Verified 278 renderings, 1,807 field rows, and preserved historical annotation values.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "output", "matrix"):
        cli.add_argument("--" + name, required=True, type=Path)
    a = cli.parse_args()
    verify(a.source, a.output, a.matrix)
