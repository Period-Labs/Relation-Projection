"""Analysis functions that derive views like "these two co-occur a lot"
(the kind of signal that could feed a "friend-likelihood" judgment) from
purely objective RowRelation data - never from source_label values, and
never written back into a Canonical Relation (docs/19 Grand Rule).

This module is deliberately separate from relproj.project_network:
edge_list/mermaid/hub/grouped are faithful re-arrangements of stored
data, while functions here combine multiple Relations into a derived
judgment. That judgment is Analysis, not Canonical Relation, and this
module never mutates or writes back to a RowRelationDocument.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from .model import RowRelationDocument


def _pair_matches(rel, a: str, b: str) -> bool:
    role_values = {f.value.raw for f in rel.role_fields()}
    return {a, b} <= role_values


def co_occurrence_analysis(
    docs: Iterable[RowRelationDocument],
    *,
    a: str,
    b: str,
) -> Dict[str, Any]:
    """Collects every objective RowRelation (from any number of
    RowRelationDocuments, e.g. a referral dataset and a contact dataset)
    that connects raw participant strings `a` and `b` in either role.
    Only role membership is used as evidence - source_label and
    attribute values (e.g. "relationship": "friend") are never read here,
    so this function cannot be swayed by a subjective label even if one
    is present in the underlying data.

    The result is explicitly tagged `"kind": "analysis"` and must never
    be written back as a Relation (docs/19). It says nothing about
    whether `a` and `b` are actually friends, close, trusted, etc. - it
    only reports how many independently recorded, objective Relations
    connect them, and what those Relations are.
    """
    evidence: List[Dict[str, Any]] = []
    for doc in docs:
        for rel in doc.relations:
            if not _pair_matches(rel, a, b):
                continue
            evidence.append(
                {
                    "relation_id": rel.relation_id,
                    "relation_kind": rel.relation_kind,
                    "directed": rel.directed,
                    "source_document": doc.source_document,
                    "roles": {f.name: f.value.raw for f in rel.role_fields()},
                }
            )

    kinds_seen = sorted({e["relation_kind"] for e in evidence})

    return {
        "kind": "analysis",
        "pair": [a, b],
        "signal_count": len(evidence),
        "relation_kinds_observed": kinds_seen,
        "evidence": evidence,
        "note": (
            "これはCanonical Relationではなく、客観的に観測されたRelationのみを根拠とする分析結果である。"
            "friend/trusted等の主観的な分類(source_label)は一切参照していない。"
            "この結果を保存モデル(Canonical Relation)へ書き戻してはならない(docs/19)。"
        ),
    }
