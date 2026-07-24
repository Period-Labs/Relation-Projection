"""Round-trip comparison / reversibility evaluation (docs/07, docs/14).

Evaluates six of docs/07's eight reversibility levels automatically:
syntax-level, structural-level, value-level, contextual-level,
identity-level, semantic-level. byte-level is reported separately as a
strict `byte_identical` flag (not conflated with value-level, per the
implementation request to keep byte-identity and meaning-identity
separate). operational-level is out of scope for this PoC (docs/99
decision 15) because it requires a real downstream business process to
test against.

contextual-level and semantic-level are NOT automatically decidable from a
pair of CSV files and are always reported as "not_automatically_checkable"
rather than force-fit into pass/fail (docs/99 decision 16).
"""
from __future__ import annotations

import csv
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List


@dataclass
class LevelResult:
    level: str
    status: str  # "pass" | "fail" | "not_automatically_checkable"
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"level": self.level, "status": self.status, "details": self.details}


def _read_rows(path: Path) -> List[List[str]]:
    with open(path, "r", newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def compare_csv(original_path: Path, regenerated_path: Path) -> Dict[str, Any]:
    original_path = Path(original_path)
    regenerated_path = Path(regenerated_path)

    original_bytes = original_path.read_bytes()
    regenerated_bytes = regenerated_path.read_bytes()
    byte_identical = original_bytes == regenerated_bytes

    try:
        orig_rows = _read_rows(original_path)
    except csv.Error as exc:
        return {
            "byte_identical": byte_identical,
            "levels": [LevelResult("syntax-level", "fail", {"error": f"original: {exc}"}).to_dict()],
            "overall": "fail",
        }
    try:
        regen_rows = _read_rows(regenerated_path)
    except csv.Error as exc:
        return {
            "byte_identical": byte_identical,
            "levels": [LevelResult("syntax-level", "fail", {"error": f"regenerated: {exc}"}).to_dict()],
            "overall": "fail",
        }

    results: List[LevelResult] = []

    # syntax-level: both parsed as well-formed CSV (guaranteed to reach here)
    results.append(
        LevelResult("syntax-level", "pass", {"note": "both files parsed as well-formed CSV"})
    )

    # structural-level: row count and per-row field count (shape only, not content)
    structural_issues = []
    if len(orig_rows) != len(regen_rows):
        structural_issues.append(f"row count differs: original={len(orig_rows)} regenerated={len(regen_rows)}")
    for i in range(min(len(orig_rows), len(regen_rows))):
        if len(orig_rows[i]) != len(regen_rows[i]):
            structural_issues.append(
                f"row {i} field count differs: original={len(orig_rows[i])} regenerated={len(regen_rows[i])}"
            )
    results.append(
        LevelResult(
            "structural-level",
            "pass" if not structural_issues else "fail",
            {"issues": structural_issues},
        )
    )

    # value-level: exact positional cell-by-cell string equality
    value_issues = []
    for i in range(min(len(orig_rows), len(regen_rows))):
        o, r = orig_rows[i], regen_rows[i]
        for j in range(min(len(o), len(r))):
            if o[j] != r[j]:
                value_issues.append(f"row {i} col {j}: original={o[j]!r} regenerated={r[j]!r}")
        if len(o) != len(r):
            value_issues.append(f"row {i}: cannot fully compare, field counts differ ({len(o)} vs {len(r)})")
    if len(orig_rows) != len(regen_rows):
        value_issues.append("row counts differ; trailing rows were not compared")
    results.append(
        LevelResult("value-level", "pass" if not value_issues else "fail", {"issues": value_issues})
    )

    # identity-level: row multiplicity (no accidental merge/split/duplication
    # change). This does NOT judge whether two identically-valued rows
    # represent the same real-world referent (person, product, or
    # anything else) - that is explicitly out of scope (no Resolution is
    # performed by this PoC, regardless of domain).
    orig_counter = Counter(tuple(r) for r in orig_rows[1:]) if orig_rows else Counter()
    regen_counter = Counter(tuple(r) for r in regen_rows[1:]) if regen_rows else Counter()
    identity_issues = []
    for row, count in orig_counter.items():
        if regen_counter.get(row, 0) != count:
            identity_issues.append(
                f"row multiplicity differs for {row!r}: original={count} regenerated={regen_counter.get(row, 0)}"
            )
    for row, count in regen_counter.items():
        if row not in orig_counter:
            identity_issues.append(f"row appears in regenerated but not original: {row!r} (x{count})")
    results.append(
        LevelResult(
            "identity-level",
            "pass" if not identity_issues else "fail",
            {
                "issues": identity_issues,
                "caveat": (
                    "この判定は行の多重度(結合・分裂・消失の有無)のみを確認する。"
                    "表記が一致するというだけでは対象の同一性を確定できないケース"
                    "(人物の同姓同名、商品の同名別コード等、ドメインを問わず起こりうる)の"
                    "実世界の同一性判定はこのPoCの範囲外であり、常に人間による確認が必要"
                    "(docs/05, docs/99決定14)。"
                ),
            },
        )
    )

    # contextual-level: not decidable from a CSV pair alone
    results.append(
        LevelResult(
            "contextual-level",
            "not_automatically_checkable",
            {
                "reason": (
                    "CSV自体にファイル名・シート名・注記などの文脈情報を保持する仕組みがないため、"
                    "CSVペアの比較だけでは判定できない。中間Relation表現のsourceフィールドを別途確認する必要がある。"
                )
            },
        )
    )

    # semantic-level: never automatable; provide a heuristic hint only
    lower_levels_pass = all(
        r.status == "pass" for r in results if r.level in ("structural-level", "value-level")
    )
    results.append(
        LevelResult(
            "semantic-level",
            "not_automatically_checkable",
            {
                "reason": "人が読んで往復前後で同じ意味だと感じるかは、本PoCでは自動判定できない。人間による確認が必要。",
                "heuristic_hint": (
                    "structural-level and value-level both pass"
                    if lower_levels_pass
                    else "structural-level or value-level failed; semantic equivalence is unlikely"
                ),
            },
        )
    )

    if any(r.status == "fail" for r in results):
        overall = "fail"
    elif any(r.status == "not_automatically_checkable" for r in results):
        overall = "pass_with_manual_review_required"
    else:
        overall = "pass"

    return {
        "byte_identical": byte_identical,
        "levels": [r.to_dict() for r in results],
        "overall": overall,
    }
