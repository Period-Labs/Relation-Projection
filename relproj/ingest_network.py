"""CSV -> RowRelation representation, for CSVs where a row is itself an
n-ary Relation between named roles (e.g. a referral connecting a referrer
and a referred, a contact link connecting a subject and a contact) rather
than a record with column attributes (see relproj.ingest for that case).

Like relproj.ingest, this never normalizes, merges, or resolves identity:
role values are kept as raw strings exactly as read, and two rows are
never combined into one relation even if every role value matches
(docs/99 decision 14, decision 18).
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List, Optional, Set

from .model import (
    ColumnDef,
    NETWORK_FORMAT_VERSION,
    Presence,
    CellValue,
    RelationField,
    RowRelation,
    RowRelationDocument,
    SourceLocator,
)


def csv_to_row_relations(
    path: Path,
    *,
    relation_kind: str,
    role_columns: Dict[str, str],
    directed: bool = True,
    source_label_columns: Optional[Set[str]] = None,
    document_name: Optional[str] = None,
    sheet: str = "Sheet1",
) -> RowRelationDocument:
    """`role_columns` maps CSV column name -> role name for the columns
    that identify a participant (e.g. {"referrer": "referrer",
    "referred": "referred"}). `source_label_columns` names columns whose
    values are subjective/social/cultural classifications asserted by the
    source data (e.g. a "relationship" column containing "friend") -
    these are preserved verbatim but tagged `kind="source_label"` rather
    than `"attribute"`, so they are never mistaken for an objective,
    Canonical fact (docs/19 Grand Rule). Every other column becomes a
    plain descriptive `attribute`.

    No column name is ever given special treatment beyond "is it in
    role_columns / source_label_columns, or not" - this function has no
    knowledge of "referral", "contact", "friend", or "sphere"; every
    label is supplied entirely by the caller. See
    relproj.canonical_policy for a warning-only safety net that flags
    attribute values which look subjective but were not declared here.
    """
    source_label_columns = source_label_columns or set()
    path = Path(path)
    document_name = document_name or path.name

    with open(path, "r", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    header = rows[0] if rows else []
    data_rows = rows[1:] if rows else []
    columns = [ColumnDef(index=i, name=name) for i, name in enumerate(header)]

    relations: List[RowRelation] = []
    for data_idx, row in enumerate(data_rows, start=1):
        source_row_number = data_idx + 1  # +1 accounts for the header row
        fields: List[RelationField] = []

        for col_idx, col_name in enumerate(header):
            if col_idx < len(row):
                raw = row[col_idx]
                presence = Presence.EMPTY if raw == "" else Presence.PRESENT
            else:
                raw = None
                presence = Presence.MISSING

            role_name = role_columns.get(col_name)
            if role_name is not None:
                kind = "role"
                field_name = role_name
            elif col_name in source_label_columns:
                kind = "source_label"
                field_name = col_name
            else:
                kind = "attribute"
                field_name = col_name

            fields.append(
                RelationField(
                    kind=kind,
                    name=field_name,
                    value=CellValue(raw=raw, presence=presence),
                    source=SourceLocator(
                        document=document_name,
                        sheet=sheet,
                        row=source_row_number,
                        column_index=col_idx,
                        column_name=col_name,
                    ),
                )
            )

        relations.append(
            RowRelation(
                relation_id=f"rel-{relation_kind}-{data_idx:06d}",
                relation_kind=relation_kind,
                directed=directed,
                row_index=data_idx,
                fields=fields,
            )
        )

    return RowRelationDocument(
        format=NETWORK_FORMAT_VERSION,
        source_document=document_name,
        source_sheet=sheet,
        columns=columns,
        relations=relations,
    )
