"""CSV -> Relation representation (Source Record -> Observation -> Interpretation -> Relation).

This module never normalizes, trims, case-folds, deduplicates, or
type-casts values. Every cell becomes exactly one CellRelation, whether or
not its column is recognized (docs/12, docs/16 constraints).

No Resolution (identity merging) happens here: each CSV row becomes its own
Record, even if two rows share the same name (docs/99 decision 14).
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import List, Optional

from .model import (
    CellRelation,
    CellValue,
    ColumnDef,
    FORMAT_VERSION,
    InterpretationStatus,
    Presence,
    Provenance,
    Record,
    RelationDocument,
    SourceLocator,
)
from .semantics import UNRESOLVED_RELATION_TYPE, relation_type_for_column


def _read_csv_rows(path: Path) -> List[List[str]]:
    with open(path, "r", newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def csv_to_relations(
    path: Path,
    *,
    document_name: Optional[str] = None,
    sheet: str = "Sheet1",
) -> RelationDocument:
    path = Path(path)
    document_name = document_name or path.name
    rows = _read_csv_rows(path)

    header = rows[0] if rows else []
    data_rows = rows[1:] if rows else []

    columns = [ColumnDef(index=i, name=name) for i, name in enumerate(header)]

    records: List[Record] = []
    for data_idx, row in enumerate(data_rows, start=1):
        source_row_number = data_idx + 1  # +1 accounts for the header row
        record_id = f"rec-{data_idx:06d}"
        max_len = max(len(header), len(row))
        cells: List[CellRelation] = []

        for col_idx in range(max_len):
            if col_idx < len(header):
                col_name = header[col_idx]
            else:
                # Row longer than header: preserve the extra value under a
                # synthetic column name rather than silently dropping it.
                col_name = f"_col{col_idx + 1}"

            if col_idx < len(row):
                raw = row[col_idx]
                presence = Presence.EMPTY if raw == "" else Presence.PRESENT
            else:
                # Ragged/short row: this column is genuinely absent for this
                # record, distinct from an explicit empty string.
                raw = None
                presence = Presence.MISSING

            known_type = relation_type_for_column(col_name)
            if known_type is not None:
                relation_type = known_type
                interpretation_status = InterpretationStatus.INTERPRETED
                interpreted_by = "column-map:v1"
                pipeline_stage = "interpretation"
            else:
                relation_type = UNRESOLVED_RELATION_TYPE
                interpretation_status = InterpretationStatus.UNRESOLVED
                interpreted_by = "raw"
                pipeline_stage = "observation"

            obs_id = f"obs-{data_idx:06d}-{col_idx:02d}"
            relation_id = f"rel-{data_idx:06d}-{col_idx:02d}"

            cells.append(
                CellRelation(
                    relation_id=relation_id,
                    relation_type=relation_type,
                    interpretation_status=interpretation_status,
                    arguments={"record": record_id, "column": col_name},
                    value=CellValue(raw=raw, presence=presence),
                    source=SourceLocator(
                        document=document_name,
                        sheet=sheet,
                        row=source_row_number,
                        column_index=col_idx,
                        column_name=col_name,
                    ),
                    provenance=Provenance(
                        observation_id=obs_id,
                        interpreted_by=interpreted_by,
                        pipeline_stage=pipeline_stage,
                    ),
                )
            )

        records.append(Record(record_id=record_id, row_index=data_idx, cells=cells))

    return RelationDocument(
        format=FORMAT_VERSION,
        source_document=document_name,
        source_sheet=sheet,
        columns=columns,
        records=records,
    )
