"""Intermediate Relation representation for the roster CSV round-trip PoC.

Design notes (see docs/02-concepts.md, docs/12-interpretation-and-unknowns.md):

- This module models a small slice of the 6-stage pipeline
  (Source Record -> Observation -> Interpretation -> Relation -> Resolution
  -> Projection) as concrete data structures. It is a recording/processing
  model, not a claim about what exists prior to what (docs/02 "重要な注意").
- Resolution is intentionally NOT modeled here: this PoC treats each CSV row
  as its own record and never merges rows, even when names match
  (docs/99 decision 14).
- `record_id` is a transformation-scoped bookkeeping identifier, not a
  permanent identifier for a person or Entity (docs/05, docs/99 decision 17).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional


class Presence(str, Enum):
    """Whether a cell had a value, an explicit empty string, or was absent
    entirely (a ragged/short row). CSV has no native way to distinguish
    "empty string" from "null" beyond this (docs/99 decision 16,
    docs/16 open questions)."""

    PRESENT = "present"
    EMPTY = "empty"
    MISSING = "missing"


class InterpretationStatus(str, Enum):
    """Whether a cell's relation_type came from the (PoC-limited) known
    column-name mapping, or was left unresolved because the column name
    was not recognized. Unknown columns are never forced into a known
    relation type (docs/12, docs/99 decision 13)."""

    INTERPRETED = "interpreted"
    UNRESOLVED = "unresolved"


@dataclass
class SourceLocator:
    """Where a value came from in the original document (docs/03 "context"/
    "provenance" elements)."""

    document: str
    sheet: str
    row: int  # 1-indexed logical CSV row; row 1 is the header row
    column_index: int  # 0-indexed
    column_name: str

    @property
    def position(self) -> str:
        return f"R{self.row}C{self.column_index + 1}"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["position"] = self.position
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SourceLocator":
        return cls(
            document=d["document"],
            sheet=d["sheet"],
            row=d["row"],
            column_index=d["column_index"],
            column_name=d["column_name"],
        )


@dataclass
class Provenance:
    """Traceability back to the Observation and pipeline stage that produced
    this Relation (docs/03 "provenance", docs/12)."""

    observation_id: str
    interpreted_by: str  # e.g. "raw" or "column-map:v1"
    pipeline_stage: str  # "observation" | "interpretation"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Provenance":
        return cls(**d)


@dataclass
class CellValue:
    raw: Optional[str]
    presence: Presence

    def to_dict(self) -> Dict[str, Any]:
        return {"raw": self.raw, "presence": self.presence.value}

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CellValue":
        return cls(raw=d["raw"], presence=Presence(d["presence"]))


@dataclass
class CellRelation:
    """A single Relation derived from one cell of the source CSV.

    This is deliberately the finest-grained unit: one cell = one Relation.
    No normalization, merging, or value transformation happens here -
    `value.raw` is always exactly the string produced by csv.reader.
    """

    relation_id: str
    relation_type: str  # e.g. "named_as", "member_of", "unresolved"
    interpretation_status: InterpretationStatus
    arguments: Dict[str, str]  # {"record": record_id, "column": column_name}
    value: CellValue
    source: SourceLocator
    provenance: Provenance

    def to_dict(self) -> Dict[str, Any]:
        return {
            "relation_id": self.relation_id,
            "relation_type": self.relation_type,
            "interpretation_status": self.interpretation_status.value,
            "arguments": self.arguments,
            "value": self.value.to_dict(),
            "source": self.source.to_dict(),
            "provenance": self.provenance.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CellRelation":
        return cls(
            relation_id=d["relation_id"],
            relation_type=d["relation_type"],
            interpretation_status=InterpretationStatus(d["interpretation_status"]),
            arguments=d["arguments"],
            value=CellValue.from_dict(d["value"]),
            source=SourceLocator.from_dict(d["source"]),
            provenance=Provenance.from_dict(d["provenance"]),
        )


@dataclass
class Record:
    """A row-scoped bundle of CellRelations. `record_id` is an internal,
    transformation-scoped reference (docs/05 "記録内部でRelationを参照する
    技術的ID") — it is NOT a claim of real-world identity, and no Resolution
    (identity merging) is performed across records in this PoC."""

    record_id: str
    row_index: int  # 1-indexed data row, excluding header; determines output order
    cells: List[CellRelation] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "row_index": self.row_index,
            "cells": [c.to_dict() for c in self.cells],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Record":
        return cls(
            record_id=d["record_id"],
            row_index=d["row_index"],
            cells=[CellRelation.from_dict(c) for c in d["cells"]],
        )


@dataclass
class ColumnDef:
    index: int
    name: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ColumnDef":
        return cls(**d)


@dataclass
class RelationDocument:
    """Top-level container. `format` is versioned and explicitly scoped to
    this PoC (docs/99 decision 12) - it is not a general Relation format."""

    format: str
    source_document: str
    source_sheet: str
    columns: List[ColumnDef]
    records: List[Record]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "format": self.format,
            "source": {"document": self.source_document, "sheet": self.source_sheet},
            "columns": [c.to_dict() for c in self.columns],
            "records": [r.to_dict() for r in self.records],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RelationDocument":
        return cls(
            format=d["format"],
            source_document=d["source"]["document"],
            source_sheet=d["source"]["sheet"],
            columns=[ColumnDef.from_dict(c) for c in d["columns"]],
            records=[Record.from_dict(r) for r in d["records"]],
        )


FORMAT_VERSION = "relation-projection.poc.v1"


# ---------------------------------------------------------------------------
# Row-as-relation model (docs/18, docs/99 decision 18)
#
# The types above model "1 row = 1 record with column attributes"
# (roster, inventory, event schedule, etc.). Some CSVs instead have
# "1 row = 1 n-ary relation between named roles" (a referral connects a
# referrer and a referred; a contact link connects a subject and a
# contact). Forcing those into CellRelation/Record would either lose the
# role structure or require inventing a fake per-row "record". Rather than
# push data into a form it does not fit, this is a backward-compatible
# *addition*: RelationDocument/Record/CellRelation above are unchanged,
# and RowRelation/RowRelationDocument below are a separate, parallel
# representation used only when the caller declares that a CSV should be
# read this way (relproj.ingest_network).
# ---------------------------------------------------------------------------


@dataclass
class RelationField:
    """One column's value within a row-scoped n-ary Relation:

    - `role`: a named participant (e.g. "referrer").
    - `attribute`: a fact the caller has positively opted into treating
      as Canonical for this relation_kind (e.g. "introduced_at"). A
      column only becomes `attribute` by explicit inclusion in
      `attribute_columns` at ingest time (relproj.ingest_network) - there
      is no default route into this kind.
    - `source_label`: whatever classification, name, or status the
      *source data* asserted for this field, which has NOT been promoted
      to Canonical. This is the default for every column that is not a
      role and was not explicitly opted into `attribute_columns` - e.g.
      "friend", "VIP", "active", "enterprise", "priority-high",
      "segment-A" are all equally valid source_label values. Whether the
      underlying classification is subjective or objective-sounding is
      NOT decided at ingest time; what matters is only whether it has
      been positively established as Canonical (docs/19 Grand Rule). A
      source_label is preserved verbatim as "the source said this" and
      is never promoted to a Canonical Relation or relation_kind.

    Which columns get which kind is decided by the caller at ingest time
    (docs/18, docs/19) - no column name (e.g. "sphere") is ever treated
    as a privileged concept in code, and no value-content blacklist
    decides this either (docs/99 decision 23)."""

    kind: str  # "role" | "attribute" | "source_label"
    name: str
    value: CellValue
    source: SourceLocator

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "name": self.name,
            "value": self.value.to_dict(),
            "source": self.source.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RelationField":
        return cls(
            kind=d["kind"],
            name=d["name"],
            value=CellValue.from_dict(d["value"]),
            source=SourceLocator.from_dict(d["source"]),
        )


@dataclass
class RowRelation:
    """A whole CSV row treated as ONE n-ary Relation, not a record.

    `relation_kind` (e.g. "referral", "contact") and `directed` are
    caller-supplied labels declared at ingest time - they are not a new
    stored type system (docs/16, docs/99 decision 18). Participant
    identity is always the raw role-value string: no identity resolution
    is performed here, consistent with docs/99 decision 14 - two rows
    with identical role values are never merged into one relation, and
    two relations that mention the same string are not asserted to be
    about the same real-world referent.

    Per the docs/19 Grand Rule, `relation_kind` must describe an
    objectively recordable act (e.g. "referral", "contact_recorded"),
    never a subjective/social classification (e.g. "friend"). This is
    enforced positively, not by a blacklist: every RowRelationDocument
    carries a mandatory `canonical_basis` (see RowRelationDocument)
    stating why its relation_kind is objectively recordable. A
    classification present in source data but not backed by such a
    basis belongs in a `source_label` field (see RelationField), not in
    `relation_kind` or in a plain `attribute` field.
    """

    relation_id: str
    relation_kind: str
    directed: bool
    row_index: int
    fields: List[RelationField] = field(default_factory=list)

    def role_fields(self) -> List[RelationField]:
        return [f for f in self.fields if f.kind == "role"]

    def attribute_fields(self) -> List[RelationField]:
        return [f for f in self.fields if f.kind == "attribute"]

    def source_label_fields(self) -> List[RelationField]:
        return [f for f in self.fields if f.kind == "source_label"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "relation_id": self.relation_id,
            "relation_kind": self.relation_kind,
            "directed": self.directed,
            "row_index": self.row_index,
            "fields": [f.to_dict() for f in self.fields],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RowRelation":
        return cls(
            relation_id=d["relation_id"],
            relation_kind=d["relation_kind"],
            directed=d["directed"],
            row_index=d["row_index"],
            fields=[RelationField.from_dict(f) for f in d["fields"]],
        )


@dataclass
class RowRelationDocument:
    """Top-level container for n-ary row-relations. Deliberately a
    separate document type from RelationDocument (not a variant field
    bolted onto it), so the existing attribute-table format is completely
    untouched by this addition.

    `canonical_basis` is mandatory and is the actual, positive gate for
    calling `relation_kind` Canonical (docs/19 Grand Rule, docs/99
    decision 23): a short, human-authored statement of why this
    relation_kind is objectively recordable (e.g. "each row is a
    timestamped introduction event logged by the referring system - any
    observer reading the same log reaches the same record"). There is no
    way to construct this document without supplying one; canonicity is
    never granted merely because a name avoided a blacklist."""

    format: str
    source_document: str
    source_sheet: str
    canonical_basis: str
    columns: List[ColumnDef]
    relations: List[RowRelation]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "format": self.format,
            "source": {"document": self.source_document, "sheet": self.source_sheet},
            "canonical_basis": self.canonical_basis,
            "columns": [c.to_dict() for c in self.columns],
            "relations": [r.to_dict() for r in self.relations],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "RowRelationDocument":
        return cls(
            format=d["format"],
            source_document=d["source"]["document"],
            source_sheet=d["source"]["sheet"],
            canonical_basis=d["canonical_basis"],
            columns=[ColumnDef.from_dict(c) for c in d["columns"]],
            relations=[RowRelation.from_dict(r) for r in d["relations"]],
        )


NETWORK_FORMAT_VERSION = "relation-projection.poc.network.v1"
