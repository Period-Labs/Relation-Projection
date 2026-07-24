"""Grand Rule support: Canonical Relations store only what different
observers could record identically from the same evidence (docs/19).
Subjective/social/cultural classifications (friend, family, trusted,
VIP, ...) must never be promoted to a Canonical Relation or relation_kind.

This module does NOT silently rewrite or reclassify data - doing that
would itself be an uncontrolled interpretation of values, which is
exactly what the rest of this codebase avoids (docs/06, docs/12). Instead:

- Callers explicitly declare which columns hold source-asserted
  subjective labels via `source_label_columns` at ingest time
  (relproj.ingest_network), the same explicit-declaration pattern used
  for `role_columns`.
- This module provides a read-only *warning* check
  (`warn_uncategorized_subjective_terms`) that flags attribute values
  which look like they might contain one of the terms below but were
  NOT declared as a source_label column - a safety net, not an
  auto-correction.

NON_CANONICAL_LABEL_TERMS is illustrative, not exhaustive (docs/19). It
reflects the terms explicitly named in the Grand Rule discussion. It is
not meant to be extended into a general sentiment/relationship
classifier - that would reintroduce the exact problem this module exists
to prevent.
"""
from __future__ import annotations

from typing import List

from .model import Presence, RowRelationDocument

NON_CANONICAL_LABEL_TERMS = frozenset(
    {
        "friend",
        "family",
        "colleague",
        "trusted",
        "close",
        "important",
        "vip",
        "influencer",
        "mentor",
        "enemy",
    }
)


def find_non_canonical_terms(value: str) -> List[str]:
    """Returns which NON_CANONICAL_LABEL_TERMS appear (case-insensitive,
    substring match) in `value`. Used only for warnings, never to alter
    stored data."""
    if not value:
        return []
    lowered = value.lower()
    return [term for term in sorted(NON_CANONICAL_LABEL_TERMS) if term in lowered]


def warn_uncategorized_subjective_terms(doc: RowRelationDocument) -> List[str]:
    """Scans every plain `attribute` field (not `role`, not already
    declared `source_label`) for NON_CANONICAL_LABEL_TERMS and returns
    one warning string per match. An empty list does not prove the data
    is free of subjective classification - it only means nothing matched
    this small, illustrative term list (docs/19 "残課題")."""
    warnings: List[str] = []
    for rel in doc.relations:
        for f in rel.fields:
            if f.kind != "attribute":
                continue
            if f.value.presence != Presence.PRESENT or not f.value.raw:
                continue
            matches = find_non_canonical_terms(f.value.raw)
            if matches:
                warnings.append(
                    f"{rel.relation_id}: attribute '{f.name}'={f.value.raw!r} looks like a "
                    f"subjective/social classification (matched: {', '.join(matches)}) but was "
                    "not declared as a source_label column. Consider re-declaring this column "
                    "with source_label_columns, or confirm this value is genuinely objective."
                )
    return warnings


def assert_no_canonical_relation_kind_is_subjective(doc: RowRelationDocument) -> List[str]:
    """Returns warnings if relation_kind itself (not an attribute value)
    matches a non-canonical term - i.e. someone tried to store a
    "friend" Relation directly rather than an objective act."""
    warnings: List[str] = []
    for rel in doc.relations:
        matches = find_non_canonical_terms(rel.relation_kind)
        if matches:
            warnings.append(
                f"{rel.relation_id}: relation_kind={rel.relation_kind!r} matches a "
                f"non-canonical, subjective term ({', '.join(matches)}). Canonical Relations "
                "must describe an observable act, not a social classification (docs/19)."
            )
    return warnings
