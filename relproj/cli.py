"""CLI for the Relation Projection roster CSV PoC.

Run with: python3 -m relproj <command> ...
(No installation required - run from the repository root.)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analysis import co_occurrence_analysis
from .canonical_policy import (
    assert_no_canonical_relation_kind_is_subjective,
    warn_uncategorized_subjective_terms,
)
from .compare import compare_csv
from .ingest import csv_to_relations
from .ingest_network import csv_to_row_relations
from .model import RelationDocument, RowRelationDocument
from .project import relations_to_csv
from .project_network import (
    context_grouped_projection,
    edge_list_projection,
    hub_centered_projection,
    mermaid_flowchart,
    row_relations_to_csv,
)


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_ingest(args: argparse.Namespace) -> int:
    doc = csv_to_relations(Path(args.input), document_name=args.document_name, sheet=args.sheet)
    _write_json(Path(args.output), doc.to_dict())
    print(
        f"wrote {args.output} ({len(doc.records)} records, {len(doc.columns)} columns)",
        file=sys.stderr,
    )
    return 0


def cmd_project(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    doc = RelationDocument.from_dict(data)
    relations_to_csv(doc, Path(args.output))
    print(f"wrote {args.output}", file=sys.stderr)
    return 0


def cmd_roundtrip(args: argparse.Namespace) -> int:
    doc = csv_to_relations(Path(args.input))
    if args.intermediate:
        _write_json(Path(args.intermediate), doc.to_dict())
        print(f"wrote {args.intermediate}", file=sys.stderr)
    relations_to_csv(doc, Path(args.output))
    print(f"wrote {args.output}", file=sys.stderr)

    if args.report or args.compare:
        report = compare_csv(args.input, args.output)
        if args.report:
            _write_json(Path(args.report), report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if report["overall"] == "fail" else 0
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    report = compare_csv(args.original, args.regenerated)
    if args.output:
        _write_json(Path(args.output), report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["overall"] == "fail" else 0


def _parse_role_specs(specs: List[str]) -> dict:
    role_columns = {}
    for spec in specs:
        col, sep, role = spec.partition("=")
        if not sep:
            raise SystemExit(f"invalid --role value (expected COLUMN=ROLE): {spec!r}")
        role_columns[col] = role
    return role_columns


def cmd_ingest_network(args: argparse.Namespace) -> int:
    role_columns = _parse_role_specs(args.role)
    source_label_columns = set(args.source_label)
    doc = csv_to_row_relations(
        Path(args.input),
        relation_kind=args.relation_kind,
        role_columns=role_columns,
        directed=args.directed,
        source_label_columns=source_label_columns,
        document_name=args.document_name,
        sheet=args.sheet,
    )
    _write_json(Path(args.output), doc.to_dict())
    print(
        f"wrote {args.output} ({len(doc.relations)} relations, {len(doc.columns)} columns, "
        f"roles={sorted(set(role_columns.values()))}, source_labels={sorted(source_label_columns)})",
        file=sys.stderr,
    )

    kind_warnings = assert_no_canonical_relation_kind_is_subjective(doc)
    for w in kind_warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    term_warnings = warn_uncategorized_subjective_terms(doc)
    for w in term_warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    return 0


def cmd_project_network(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    doc = RowRelationDocument.from_dict(data)

    if args.mode == "csv":
        if not args.output:
            raise SystemExit("--mode csv には -o/--output が必要です")
        row_relations_to_csv(doc, Path(args.output))
        print(f"wrote {args.output}", file=sys.stderr)
        return 0

    if args.mode == "edges":
        result = edge_list_projection(doc)
    elif args.mode == "mermaid":
        text, notes = mermaid_flowchart(doc, center=args.center)
        result = {"mermaid": text, "notes": notes}
    elif args.mode == "hub":
        if not args.center:
            raise SystemExit("--mode hub には --center が必要です")
        result = hub_centered_projection(doc, center=args.center)
    elif args.mode == "grouped":
        if not args.by:
            raise SystemExit("--mode grouped には --by が必要です")
        result = context_grouped_projection(doc, group_by_field=args.by)
    else:
        raise SystemExit(f"unknown mode: {args.mode}")

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        _write_json(Path(args.output), result)
    print(text)
    return 0


def cmd_analyze_pair(args: argparse.Namespace) -> int:
    docs = []
    for path in args.relations:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        docs.append(RowRelationDocument.from_dict(data))
    if not docs:
        raise SystemExit("analyze-pair には少なくとも1つのRelation JSON(--relations)が必要です")

    result = co_occurrence_analysis(docs, a=args.a, b=args.b)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        _write_json(Path(args.output), result)
    print(text)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="relproj",
        description=(
            "Relation Projection PoC: roster CSV round-trip via a Relation "
            "intermediate representation. See docs/17-poc-implementation.md."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest", help="CSV を Relation 表現(JSON)へ変換する")
    p_ingest.add_argument("input", help="入力CSVファイル")
    p_ingest.add_argument("-o", "--output", required=True, help="出力するRelation JSONファイル")
    p_ingest.add_argument("--document-name", default=None, help="sourceに記録するdocument名(既定: 入力ファイル名)")
    p_ingest.add_argument("--sheet", default="Sheet1", help="sourceに記録するsheet名(既定: Sheet1)")
    p_ingest.set_defaults(func=cmd_ingest)

    p_project = sub.add_parser("project", help="Relation 表現(JSON)を CSV へ Projection する")
    p_project.add_argument("input", help="入力Relation JSONファイル")
    p_project.add_argument("-o", "--output", required=True, help="出力CSVファイル")
    p_project.set_defaults(func=cmd_project)

    p_roundtrip = sub.add_parser("roundtrip", help="CSV -> Relation -> CSV を一括実行する")
    p_roundtrip.add_argument("input", help="入力CSVファイル")
    p_roundtrip.add_argument("-o", "--output", required=True, help="再生成するCSVファイル")
    p_roundtrip.add_argument("--intermediate", default=None, help="中間Relation表現(JSON)を保存するパス(省略可)")
    p_roundtrip.add_argument("--report", default=None, help="比較レポート(JSON)を保存するパス(指定するとcompareも実行)")
    p_roundtrip.add_argument("--compare", action="store_true", help="実行後にcompareも行い、標準出力へ結果を出す")
    p_roundtrip.set_defaults(func=cmd_roundtrip)

    p_compare = sub.add_parser("compare", help="元CSVと再生成CSVを比較し、可逆性レベルごとの評価をJSONで出力する")
    p_compare.add_argument("original", help="元のCSVファイル")
    p_compare.add_argument("regenerated", help="再生成されたCSVファイル")
    p_compare.add_argument("-o", "--output", default=None, help="比較レポート(JSON)を保存するパス(省略可)")
    p_compare.set_defaults(func=cmd_compare)

    p_ingest_net = sub.add_parser(
        "ingest-network",
        help="1行=1件のn項Relationとして扱うCSV(紹介・接触ネットワーク等)をRelation表現(JSON)へ変換する",
    )
    p_ingest_net.add_argument("input", help="入力CSVファイル")
    p_ingest_net.add_argument("-o", "--output", required=True, help="出力するRelation JSONファイル")
    p_ingest_net.add_argument(
        "--relation-kind", required=True, help="この行が表すRelationの種類を示すラベル(例: referral, contact)"
    )
    p_ingest_net.add_argument(
        "--role",
        action="append",
        default=[],
        metavar="COLUMN=ROLE",
        help="役割(参加者)として扱う列。複数指定可。指定しなかった列はすべて属性として扱う",
    )
    p_ingest_net.add_argument(
        "--directed",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="有向Relationとして記録する(既定: 有向)。--no-directedで無向として記録する",
    )
    p_ingest_net.add_argument(
        "--source-label",
        action="append",
        default=[],
        metavar="COLUMN",
        help=(
            "入力元による主観的・社会的な分類(friend, colleague等)を保持する列。複数指定可。"
            "Canonical Relationへは昇格させず、source_labelとして保存する(docs/19)"
        ),
    )
    p_ingest_net.add_argument("--document-name", default=None)
    p_ingest_net.add_argument("--sheet", default="Sheet1")
    p_ingest_net.set_defaults(func=cmd_ingest_network)

    p_project_net = sub.add_parser(
        "project-network",
        help="Relation表現(JSON)から CSV/edge list/Mermaid/hub-centered/context-grouped のいずれかへProjectionする",
    )
    p_project_net.add_argument("input", help="入力Relation JSONファイル(ingest-networkの出力)")
    p_project_net.add_argument(
        "--mode", required=True, choices=["csv", "edges", "mermaid", "hub", "grouped"], help="生成するProjectionの種類"
    )
    p_project_net.add_argument("-o", "--output", default=None, help="出力先パス(省略時は標準出力のみ)")
    p_project_net.add_argument(
        "--center", default=None, help="mode=hub(必須)/mode=mermaid(任意)で使う中心ノードの生文字列"
    )
    p_project_net.add_argument(
        "--by", default=None, help="mode=groupedで使う、グルーピング対象の属性フィールド名(任意の名前を指定可能)"
    )
    p_project_net.set_defaults(func=cmd_project_network)

    p_analyze = sub.add_parser(
        "analyze-pair",
        help=(
            "客観的なRelationのみを根拠に、2者間の関係の分析(Analysis)を出力する。"
            "friend等のsource_labelは使用せず、結果はCanonical Relationとして保存できない"
        ),
    )
    p_analyze.add_argument(
        "--relations",
        action="append",
        default=[],
        required=True,
        metavar="PATH",
        help="ingest-networkで生成したRelation JSON(複数指定可。例: 紹介データと接触データの両方)",
    )
    p_analyze.add_argument("--a", required=True, help="1人目の参加者(生文字列)")
    p_analyze.add_argument("--b", required=True, help="2人目の参加者(生文字列)")
    p_analyze.add_argument("-o", "--output", default=None, help="分析結果(JSON)を保存するパス(省略可)")
    p_analyze.set_defaults(func=cmd_analyze_pair)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
