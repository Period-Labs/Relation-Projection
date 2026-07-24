"""Relation representation -> CSV (Projection).

Reconstructs header, column order, row order, cell values, blank/empty vs
missing distinction, and duplicate rows exactly from the Relation
representation. Performs no aggregation, dedup, sorting, or value
normalization (docs/06 Projection conditions).
"""
from __future__ import annotations

import csv
from pathlib import Path

from .model import Presence, RelationDocument


def relations_to_csv(doc: RelationDocument, path: Path) -> None:
    path = Path(path)
    header = [c.name for c in sorted(doc.columns, key=lambda c: c.index)]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)

        for record in sorted(doc.records, key=lambda r: r.row_index):
            cells_by_index = {c.source.column_index: c for c in record.cells}
            if not cells_by_index:
                writer.writerow([])
                continue

            # Missing cells only ever occur as a trailing suffix (a row
            # shorter than the header produces MISSING for the columns it
            # never reached) - so the row's true length is one past the
            # last non-missing column index. This may exceed the header
            # length if the original row had unexpected extra columns.
            present_indexes = [
                idx for idx, c in cells_by_index.items() if c.value.presence != Presence.MISSING
            ]
            row_length = (max(present_indexes) + 1) if present_indexes else 0

            row_out = []
            for idx in range(row_length):
                cell = cells_by_index.get(idx)
                if cell is None or cell.value.raw is None:
                    row_out.append("")
                else:
                    row_out.append(cell.value.raw)
            writer.writerow(row_out)
