# 最初のPoC実装(Excel/CSV名簿の往復)

本ドキュメントは、docs/14(名簿PoCの設計)を実装した最初のコードの実装ノートである。**この実装はH1〜H4を証明するものではなく、表形式の名簿という1つの表現について、それらを反証可能な形で検証する最初の実験である**(README, docs/01)。ここで採用した判断の多くはPoC限定であり、一般仕様として確定したものではない。詳細な理由はdocs/99の各決定を参照。

## 構成
- 言語: Python 3(標準ライブラリのみ、追加インストール不要)。`csv`モジュールがRFC4180相当のクォート・エスケープを標準で扱えるため採用した。
- パッケージ: `relproj/`(リポジトリ直下)。`python3 -m relproj <command>` で実行する(インストール手順不要。リポジトリのルートから実行すること)。
- テスト: `unittest`(標準ライブラリ)。`python3 -m unittest discover -s tests -t . -v`

```
relproj/
  model.py       # 中間Relation表現のデータ構造
  semantics.py    # 列名 -> relation_type の対応表(PoC限定、docs/99決定13)
  ingest.py       # CSV -> Relation表現
  project.py      # Relation表現 -> CSV
  compare.py      # 往復比較・可逆性レベル判定
  cli.py          # CLIエントリポイント
tests/
  fixtures/        # 10種類のfixture CSV
  test_roundtrip.py
  test_compare.py
```

## 中間Relation表現(JSON)
docs/13のYAML仮記法は議論用のスケッチであり、正式仕様ではない(docs/13冒頭)。実装では標準ライブラリのみで完結させるためJSONを採用した(docs/99決定12)。形式は `format: "relation-projection.poc.v1"` としてPoC限定であることを明示している。

1レコード(1行)は、セルごとに1つの `CellRelation` を持つ。各 `CellRelation` には少なくとも次を含む。

| フィールド | 対応する要求 |
|---|---|
| `source.document` / `source.sheet` | source document / source sheet相当 |
| `source.row` / `source.column_index` / `source.column_name` | source row / source column |
| `value.raw` | raw value(csv.readerが返す文字列そのまま。型変換・trim・正規化なし) |
| `value.presence` | value presence(`present` / `empty` / `missing`) |
| `source.position` | source position(例: `R2C1`) |
| `relation_type` | relation type |
| `arguments` | relation arguments(`{"record": record_id, "column": column_name}`) |
| `interpretation_status` | interpretation status(`interpreted` / `unresolved`) |
| `provenance` | provenance(observation_id、どの規則で解釈されたか、パイプライン段階) |
| `columns` 配列・`records` 配列の順序 | projectionに必要な列順・行順(JSON配列の順序で保持) |
| `record_id` | 一意な記録単位を追跡するための内部識別子 |

`record_id`(例: `rec-000001`)は行の出現順に基づく決定的な採番であり、**人物やEntityの恒久IDではない**(docs/05「記録内部でRelationを参照する技術的ID」、docs/99決定17)。この値は今回の変換処理の範囲でのみ意味を持つ。

## パイプライン段階との対応
docs/02の6段階のうち、本PoCが実装している範囲は次の通り(docs/02「重要な注意」の通り、これは認識論的・処理上のモデルであり、存在論の主張ではない)。

| 段階 | 実装での対応 |
|---|---|
| Source Record | `csv.reader` が返す生の行データ(改変前) |
| Observation | 列名によるセルの機械的な切り出し(`ingest.py` のループ本体) |
| Interpretation | `semantics.py` の対応表による `relation_type` の付与(既知の列のみ) |
| Relation | `CellRelation` オブジェクト |
| Resolution | **実装していない(意図的)**。1行=1レコードとして扱い、表記が一致しても統合しない(docs/99決定14) |
| Projection | `project.py` の `relations_to_csv` |

## 列名 -> relation_type 対応表(PoC限定)
`relproj/semantics.py` の `KNOWN_COLUMN_SEMANTICS` は、`name`/`氏名`、`email`/`メール`、`department`/`所属`、`employee_id`/`社員番号` などごく少数の列名だけを対象にした暫定的な対応表である。**これは一般的なRelation語彙として確定するものではない**(docs/99決定13)。対応表にない列名は `relation_type="unresolved"`、`interpretation_status="unresolved"` として扱われ、生の値はそのまま保持される(削除・型変換・強制マッピングはしない)。

## 可逆性レベルの判定(`compare.py`)
docs/07の8レベルのうち、CSVペアの比較から自動判定するのは次の6つ。

- **syntax-level**: 双方が有効なCSVとして解析できるか
- **structural-level**: 行数・各行のフィールド数(形だけを見る。内容は見ない)
- **value-level**: セルごとの完全一致(位置ベース)
- **identity-level**: 行の多重度(結合・分裂・消失の有無)。**表記の一致だけでは対象の同一性を確定できないケース(人物の同姓同名、商品の同名別コード等)の実世界の同一性判定は行わない**(本PoCはResolutionを実装していないため、判定不能。レポートに常に注記を含める)
- **contextual-level**: 常に `not_automatically_checkable`。CSV自体にファイル名・シート名等を保持する仕組みがないため
- **semantic-level**: 常に `not_automatically_checkable`。人が読んで同じ意味かは自動判定できないため

byte-levelとoperational-levelはこの6レベルに含めていない(docs/99決定15)。
- byte-levelは `byte_identical` という独立したフラグとして分離して報告する。**バイト一致と意味上の一致は明確に分けている**: 例えば `csv.writer` は既定で改行コードとして `\r\n` を用いるため、fixtureファイル(`\n`で保存)との往復比較では `byte_identical` は常に `false` になるが、value-levelは `pass` になる。これは実装の不具合ではなく、byte-levelとsyntax-level/value-levelが独立した観点であることの実例である。
- operational-levelは、実際の業務処理と接続しないと判定できないため、本PoCの範囲外。

「自動判定不可」と報告されたレベルを、成功として扱わないこと。`overall` は、いずれかのレベルが `fail` なら `fail`、`fail`が無く`not_automatically_checkable`が1つでもあれば `pass_with_manual_review_required`、すべて `pass` の場合のみ `pass` とする。contextual-levelとsemantic-levelは常に自動判定不可のため、**`overall` が単純な `pass` になることはない**(常に人間による確認が必要、という設計上の判断)。

## CLI使用例
```bash
# CSV -> Relation表現(JSON)
python3 -m relproj ingest tests/fixtures/01_simple.csv -o /tmp/relations.json

# Relation表現(JSON) -> CSV
python3 -m relproj project /tmp/relations.json -o /tmp/regenerated.csv

# 往復変換を一括実行し、比較レポートも出力
python3 -m relproj roundtrip tests/fixtures/01_simple.csv -o /tmp/rt.csv --report /tmp/report.json

# 元CSVと再生成CSVを比較(可逆性レベルごとに判定、JSON出力)
python3 -m relproj compare tests/fixtures/01_simple.csv /tmp/rt.csv
```
終了コードは、いずれかのレベルが `fail` の場合に `1`、それ以外は `0`。

## テスト
```bash
python3 -m unittest discover -s tests -t . -v
```
`tests/fixtures/` には、名簿(単純/空欄/先頭ゼロ/重複行/同姓同名/未知の列/クォート・改行/列順/空文字列と欠損/意図的な損失ケース)に加え、**人物を含まない4種のfixture**(在庫表・イベント予定表・設備点検記録・キー値設定表)がある。`test_compare.py` は、成功ケースだけでなく、`10_lossy_case_original.csv` と `10_lossy_case_corrupted.csv` の比較によって、compareが損失(値の書き換え・並び替え)を正しく検出できることも確認している。`test_non_person_fixtures.py` は、これらの人物を含まないfixtureが `relproj/ingest.py` / `relproj/project.py`(名簿PoC用に書いたのと同じコード、変更なし)でそのまま往復し、かつすべての列が `relation_type="unresolved"` になる(=`semantics.py` の対応表が人物ドメインの外へ何も漏れ出さない)ことを確認する。詳細はdocs/18を参照。

## 既知の限界(このPoCで検出できないこと)
- **CSVはNULL相当値と空文字列を区別する標準的な手段を持たない。** 本実装は「missing(欄自体が無い、ragged row)」と「empty(空文字列として存在する)」の2状態のみを区別し、それ以上の「NULLの意図的な表現」は扱わない。これはCSVというフォーマット自体の制約であり、実装の不備ではない(docs/16に追記)。
- **contextual-level・semantic-levelは自動化されていない。** 常に人間によるレビューが必要という結果を返す。
- **表記の一致だけでは対象の同一性を確定できないケースの実世界の同一性(例: 同姓同名が同一人物か、同名商品が同一在庫か)は判定しない。** Resolutionを実装していないため、そもそも判定の対象にしていない。
- Excel形式(.xlsx)そのものの読み書きは未実装。ただし `source.sheet` フィールド・列/行の構造化・単一セル=単一Relationという設計は、複数シートやセル書式(将来的な型情報)への拡張を妨げない構成にしてある。
- 1行が1つの記録(属性の集まり)ではなく、1行そのものが複数の役割を持つ参加者間の関係(例: 紹介、接触)を表すCSVは、本セクションで説明した`CellRelation`モデルでは自然に表現できない。この拡張はdocs/18(Relation Network Projection)を参照。
- `semantics.py`(named_as, used_email, member_of, identified_as)はいずれも観測可能な行為・記録を指すラベルであり、friend等の主観的分類は含まれない。主観的分類の扱いはdocs/19(Canonical Relation設計原則)を参照。
