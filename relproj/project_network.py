"""RowRelation representation -> CSV (structural round-trip) and ->
network-shaped Projections (edge list, Mermaid, hub-centered,
context-grouped).

Hub-centered / chain / network views are *Projections* of the same
Relation set, produced by different Projection conditions (which node is
the center, which direction, which relation_kind, which context field,
what depth) - they are not new stored concepts (docs/16, docs/99 decision
18). "Sphere" is not a concept here at all: `context_grouped_projection`
groups by whatever attribute field name the caller passes in, and
`hub_centered_projection` recenters on whatever raw string the caller
passes in. Node/participant identity in every function below is the raw
role-value string - no identity resolution is performed, so identically
spelled values are treated as the same node without asserting they are
the same real-world referent (docs/99 decision 14).
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .model import Presence, RowRelationDocument


def row_relations_to_csv(doc: RowRelationDocument, path: Path) -> None:
    """Reconstructs the original CSV exactly (header, column order, row
    order, values, missing/empty distinction) from a RowRelationDocument.
    Mirrors relproj.project.relations_to_csv's ragged-row handling."""
    path = Path(path)
    header = [c.name for c in sorted(doc.columns, key=lambda c: c.index)]

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        for rel in sorted(doc.relations, key=lambda r: r.row_index):
            fields_by_index = {f.source.column_index: f for f in rel.fields}
            if not fields_by_index:
                writer.writerow([])
                continue
            present_indexes = [
                idx for idx, f in fields_by_index.items() if f.value.presence != Presence.MISSING
            ]
            row_length = (max(present_indexes) + 1) if present_indexes else 0
            row_out = []
            for idx in range(row_length):
                f = fields_by_index.get(idx)
                row_out.append("" if (f is None or f.value.raw is None) else f.value.raw)
            writer.writerow(row_out)


def edge_list_projection(doc: RowRelationDocument) -> Dict[str, Any]:
    """Generic binary edge list: for relations with exactly two role
    fields (the current fixtures - referral, contact). Relations with a
    different number of roles are reported, not silently dropped, in
    `notes` (docs/16: n-ary edges beyond 2 roles are a known gap, see
    docs/18 stage assessment)."""
    edges = []
    notes = [
        "ノードキーはロール値の生文字列であり、同一文字列を同一実体とみなす同一性解決は行っていない。",
        "attributesの値はraw文字列のみを含み、presence(空欄/欠損の区別)は含まない。区別が必要な場合はRelation JSON本体を参照すること。",
        "source/provenance(元のCSVの行・列位置)はこの出力に含まれない。",
    ]
    skipped = 0
    for rel in doc.relations:
        roles = rel.role_fields()
        if len(roles) != 2:
            skipped += 1
            continue
        a, b = roles[0], roles[1]
        edges.append(
            {
                "relation_id": rel.relation_id,
                "relation_kind": rel.relation_kind,
                "directed": rel.directed,
                "from": {"role": a.name, "value": a.value.raw, "presence": a.value.presence.value},
                "to": {"role": b.name, "value": b.value.raw, "presence": b.value.presence.value},
                "attributes": {f.name: f.value.raw for f in rel.attribute_fields()},
            }
        )
    if skipped:
        notes.append(
            f"{skipped}件のRelationは役割(role)がちょうど2つではなかったため、"
            "この2項edge_listからは除外した(n項Relationのedge_list化は未実装、docs/18)。"
        )
    return {"edges": edges, "notes": notes}


def _mermaid_escape(text: Optional[str]) -> str:
    if text is None:
        return ""
    return text.replace('"', "'")


def mermaid_flowchart(
    doc: RowRelationDocument,
    *,
    center: Optional[str] = None,
    direction: str = "LR",
) -> Tuple[str, List[str]]:
    """Renders a Mermaid flowchart from the same edge set as
    edge_list_projection. If `center` is given, only relations touching
    that raw role value (in any role) are included - a hub-centered view;
    otherwise every relation is included - a full chain/network view.
    This is a derived, verification-only representation: it is not parsed
    back into Relations, and is not the stored model (docs/16)."""
    report = edge_list_projection(doc)
    notes = list(report["notes"])
    notes.append(
        "Mermaidのedgeラベルにはrelation_kindのみを表示する。属性(introduced_at等)は"
        "edge_listまたはRelation JSON側で確認すること。"
    )
    notes.append(
        "ロールがempty/missing(起点、参加者不明)の行は、edgeとしては描画されず、"
        "存在する側のノードのみ登録される。起点であることを示す特別な印はない。"
    )

    node_ids: Dict[str, str] = {}
    declared: Set[str] = set()
    lines = [f"flowchart {direction}"]

    def ensure_node(raw: Optional[str]) -> str:
        key = raw if raw is not None else "(empty)"
        if key not in node_ids:
            node_ids[key] = f"n{len(node_ids)}"
        nid = node_ids[key]
        if nid not in declared:
            lines.append(f'    {nid}["{_mermaid_escape(raw)}"]')
            declared.add(nid)
        return nid

    included = 0
    for edge in report["edges"]:
        from_present = edge["from"]["presence"] == "present"
        to_present = edge["to"]["presence"] == "present"
        from_value = edge["from"]["value"]
        to_value = edge["to"]["value"]

        if center is not None:
            touches_center = (from_present and from_value == center) or (
                to_present and to_value == center
            )
            if not touches_center:
                continue

        to_id = ensure_node(to_value) if to_present else None
        if not from_present:
            included += 1
            continue

        from_id = ensure_node(from_value)
        if to_present:
            arrow = "-->" if edge["directed"] else "---"
            label = _mermaid_escape(edge["relation_kind"])
            lines.append(f'    {from_id} {arrow}|"{label}"| {to_id}')
        included += 1

    if included == 0:
        notes.append("center条件に一致するRelationが1件もなかった。")

    return "\n".join(lines), notes


def hub_centered_projection(doc: RowRelationDocument, *, center: str) -> Dict[str, Any]:
    """All relations where `center` appears as any role's raw value - a
    "relation neighborhood" / hub-centered projection. Re-centering is
    just calling this again with a different `center` string; nothing
    about the stored Relation set changes (docs/16, docs/99 decision 18)."""
    neighbors = []
    for rel in doc.relations:
        roles = rel.role_fields()
        if not any(f.value.raw == center for f in roles):
            continue
        neighbors.append(
            {
                "relation_id": rel.relation_id,
                "relation_kind": rel.relation_kind,
                "directed": rel.directed,
                "roles": {f.name: f.value.raw for f in roles},
                "attributes": {f.name: f.value.raw for f in rel.attribute_fields()},
            }
        )
    return {
        "center": center,
        "relations": neighbors,
        "notes": [
            "centerはロールの種類を問わず、値が一致するかどうかだけで判定する"
            "(例: referrerでもreferredでも、subjectでもcontactでも)。",
            "同じ文字列を同じ対象とみなしており、実世界の同一性を確認したものではない。",
        ],
    }


def context_grouped_projection(doc: RowRelationDocument, *, group_by_field: str) -> Dict[str, Any]:
    """Groups relations by any attribute field name - "sphere",
    "referral_type", "status", or any other name at all. No field name is
    privileged; this is plain grouping by an arbitrary classification
    axis (docs/16). Relations missing that attribute (absent, empty, or
    not present as an attribute at all) are grouped under "(none)"."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for rel in doc.relations:
        attr = next((f for f in rel.attribute_fields() if f.name == group_by_field), None)
        key = attr.value.raw if (attr is not None and attr.value.presence == Presence.PRESENT) else "(none)"
        groups.setdefault(key, []).append(
            {
                "relation_id": rel.relation_id,
                "relation_kind": rel.relation_kind,
                "roles": {f.name: f.value.raw for f in rel.role_fields()},
            }
        )
    return {"group_by": group_by_field, "groups": groups}
