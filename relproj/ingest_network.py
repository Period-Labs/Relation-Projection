"""CSV -> RowRelation representation, for CSVs where a row is itself an
n-ary Relation between named roles (e.g. a referral connecting a referrer
and a referred, a contact link connecting a subject and a contact) rather
than a record with column attributes (see relproj.ingest for that case).

Like relproj.ingest, this never normalizes, merges, or resolves identity:
role values are kept as raw strings exactly as read, and two rows are
never combined into one relation even if every role value matches
(docs/99 decision 14, decision 18).

Canonicity is granted positively, not by a blacklist (docs/19 Grand
Rule, docs/99 decision 23):

- `canonical_basis` is a required argument. There is no way to call this
  function without stating, in the open, why `relation_kind` is
  objectively recordable.
- A column only becomes a Canonical `attribute` field if the caller
  explicitly lists it in `attribute_columns`. Every other non-role
  column defaults to `source_label` - the safe, "not yet Canonical"
  bucket - regardless of whether its value looks subjective or not. No
  automated check decides this by scanning values.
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
    canonical_basis: str,
    role_columns: Dict[str, str],
    attribute_columns: Optional[Set[str]] = None,
    directed: bool = True,
    source_label_columns: Optional[Set[str]] = None,
    document_name: Optional[str] = None,
    sheet: str = "Sheet1",
) -> RowRelationDocument:
    """`role_columns` maps CSV column name -> role name for the columns
    that identify a participant (e.g. {"referrer": "referrer",
    "referred": "referred"}).

    `canonical_basis` must be a non-empty statement of why `relation_kind`
    is objectively recordable (docs/19) - this is required, not optional,
    and is the actual mechanism that admits `relation_kind` as Canonical.

    `attribute_columns` names the columns the caller positively opts into
    treating as Canonical facts about the relation (e.g. {"introduced_at"}).
    Every column NOT in `role_columns` or `attribute_columns` becomes
    `source_label` by default - this includes any column the caller simply
    didn't think to classify, whether its values look subjective ("friend")
    or not ("active", "segment-A"). Whether a label is subjective is not a
    question this function (or any automated check) answers; only an
    explicit `attribute_columns` opt-in promotes a column to Canonical.

    `source_label_columns`, if given, is purely a documentation/sanity-check
    aid: it must not overlap `role_columns` or `attribute_columns`, but
    listing a column there has no effect beyond that check, since
    source_label is already the default for anything not explicitly
    promoted. It exists so callers can state their intent explicitly rather
    than relying on silent fallthrough.

    No column name is ever given special treatment beyond "is it in
    role_columns / attribute_columns, or not" - this function has no
    knowledge of "referral", "contact", "friend", or "sphere"; every label
    is supplied entirely by the caller. See relproj.canonical_policy for an
    advisory lint (not a gate) over the choices made here.
    """
    if not canonical_basis or not canonical_basis.strip():
        raise ValueError(
            "canonical_basis is required: state why relation_kind "
            f"{relation_kind!r} is objectively recordable (docs/19). "
            "There is no default - Canonical status must be claimed explicitly."
        )

    attribute_columns = attribute_columns or set()
    source_label_columns = source_label_columns or set()
    overlap = attribute_columns & source_label_columns
    if overlap:
        raise ValueError(f"columns cannot be both attribute_columns and source_label_columns: {overlap}")
    role_overlap = (attribute_columns | source_label_columns) & set(role_columns)
    if role_overlap:
        raise ValueError(f"columns cannot be both role_columns and attribute/source_label columns: {role_overlap}")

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
            elif col_name in attribute_columns:
                kind = "attribute"
                field_name = col_name
            else:
                # Default: not positively promoted to Canonical, so it
                # is preserved as a source_label - regardless of whether
                # col_name was also listed in source_label_columns.
                kind = "source_label"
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
        canonical_basis=canonical_basis,
        columns=columns,
        relations=relations,
    )
