# Relationのネットワーク的なProjection(紹介・接触の実装検証)

本ドキュメントは、名簿PoC(docs/14, docs/17)の実装が、意図せず「人物属性CSV専用の変換器」になっていないかを検証した結果と、その過程で追加した拡張(docs/99決定18)を記録する。

> **更新**: `contact_network.csv`の`relationship`/`sphere`列にはfriend/colleague/family等の主観的な分類が含まれる。これらをCanonical Relationとして保存しないための設計原則(Grand Rule)をdocs/19にまとめた。本ドキュメントのCLI例は、`--source-label`を用いてこれらの列を明示的に宣言する形に更新している。

## 検証の目的
現行のPoCが、次のような暗黙の前提に依存していないかを確認する。

- 1行 = 1人物
- 列 = 人物属性
- 氏名やメールアドレスが人物を表す

検証は2段階で行った。

1. **人物を含まないCSV(在庫表・イベント予定表・設備点検記録・キー値設定表)で、既存のパイプラインが無改造で動くか**(docs/17、`tests/test_non_person_fixtures.py`)。結果: 無改造で動作した。`relproj/ingest.py`・`relproj/project.py`・`relproj/compare.py`は一切変更していない。すべての列が`relation_type="unresolved"`になる(=`semantics.py`の対応表が人物ドメインの外に漏れ出さない)ことも確認した。
2. **名簿を「人物属性の並び」ではなく「人物・組織間のRelationを表へProjectionしたもの」として扱えるか**(Referral Chain, Contact Network)。結果: 既存の`CellRelation`(1セル=1属性値)モデルでは、1行が2人以上のrole付き参加者を持つ関係(紹介: referrer/referred、接触: subject/contact)を自然に表現できないことが分かった。無理に既存形式へ押し込めず、**後方互換の拡張**として`RowRelation`表現を追加した(docs/99決定18)。

## 名簿の定義の拡張(docs/14への追記)
docs/14が定義する名簿PoCの対象を、次のように拡張する。既存の定義(1行1人の属性表としての名簿)を置き換えるのではなく、その特殊ケースとして位置づけ直す。

> 名簿とは、人物属性を並べた表に限定しない。人物・組織・接点・紹介・所属・履歴等のRelationを、特定用途の表へProjectionしたものも含む。「1行1人の属性表」は、Relationの参加者がちょうど1人で、かつ観点が"その人物についての属性一覧"である場合の、特殊なProjectionの結果である。

## RowRelationモデル(`relproj/model.py`)
既存の`RelationDocument`/`Record`/`CellRelation`(属性表用)は無変更。新たに`RowRelationDocument`/`RowRelation`/`RelationField`を追加した。

- `RowRelation`は1行=1つのn項Relation。`fields`(列順を保持するリスト)の各要素は `kind: "role" | "attribute"` を持つ。
- role(例: referrer, referred / subject, contact)と attribute(例: introduced_at, sphere, strength)の区別は、**呼び出し側がingest時に明示的に指定する**(`role_columns`引数)。列名から自動推論はしない(docs/12「列名から意味を推論する場合はInterpretationとして明示する」を踏まえ、ここでは明示的な設定そのものが宣言的なInterpretationにあたる)。
- 参加者の識別は常にロール値の生文字列。**同一性解決は行わない**(docs/99決定14を拡張)。同じ文字列は同じノードとして扱われるが、これは同一人物・同一対象であることの確認ではない。
- `relation_id`はrelation_kindと行番号から決定的に採番され(`rel-{kind}-{連番}`)、参加者(人物等)のIDとして解釈できない値になっている。

## Hub / Chain / Network は保存概念ではない
Referral ChainもContact Sphere(俗称)も、新しい保存概念として実装・文書化していない。

```
Relation
  ↓ Projection条件(中心ノード・方向・関係種別・文脈・時点・深さ)
Hub / Chain / Network
```

実装・用語としては次を採用した(`relproj/project_network.py`)。

| 関数 | 役割 | 対応する俗称 |
|---|---|---|
| `edge_list_projection` | 2ロールのRelationを機械判読可能なedge listへ変換 | - |
| `mermaid_flowchart` | 上記と同じedge集合からMermaidの検証用可視化を生成(保存モデルではない) | Chain/Network図 |
| `hub_centered_projection` | 指定した1つの生文字列を中心に、その値がどのロールにでも現れるRelationを抽出 | "Contact Sphere" |
| `context_grouped_projection` | 指定した**任意の**属性フィールド名でグルーピング(`sphere`列に限らない) | sphere別グルーピング |

`sphere`という列名は、fixture上のただの属性の一例として扱っており、コード上どこにも `sphere` という語は現れない(`context_grouped_projection`は`group_by_field`という任意の文字列を受け取るだけ)。`tests/test_network_relations.py`の`test_context_grouped_by_arbitrary_other_field`は、`sphere`の代わりに`relationship`でグルーピングしても同じ関数がそのまま動くことを確認している。

## 構造上の確認(レビュー結果)
| 観点 | 結果 |
|---|---|
| row_id/record_idがperson_idとして使われていないか | されていない。`RowRelation.relation_id`は`rel-{kind}-{連番}`で、いかなるロール値とも一致しない(`test_row_count_and_roles`で検証)。 |
| 1行1人物という前提がコードに埋め込まれていないか | 埋め込まれていない。`csv_to_row_relations`は人物・referral・contactを一切知らず、`role_columns`と`relation_kind`は呼び出し側が渡す任意の文字列(`test_ingest_network_works_for_arbitrary_role_and_kind_names`で無関係な部品組み立てデータでも動作することを確認)。 |
| relation argumentsにroleを持たせられるか | 持たせられる(`RelationField.kind == "role"`)。 |
| directedとundirectedを区別できるか | `RowRelation.directed`フィールドで区別可能(モデルレベル)。ただし現在の2 fixtureはいずれも`directed=True`で記録している(生成時に人手で解釈すべき"相互関係かどうか"は未解決、docs/16参照)。 |
| 同じargument間に複数Relationを保持できるか | できる。各行が独立した`RowRelation`であり、統合しない(referral: 山田太郎→鈴木花子が2回、contact: 同ペアでLinkedIn/名刺交換の2件、いずれもテストで確認)。 |
| Relation自体に日時・文脈・根拠・状態を付与できるか | できる(`attribute_fields()`: introduced_at/context/referral_type/status、sphere/relationship/strength/last_contact_at/context/source)。 |
| 関係の連鎖や分岐をRelation JSONから再構成できるか | できる。`edge_list_projection`とMermaid出力で、分岐・合流・循環を実際に確認した。 |
| 中心人物を変えて再Projectionできるか | できる。`hub_centered_projection(doc, center=...)`を異なる文字列で呼ぶだけで、Relation集合自体は変更しない。 |
| 循環関係を壊さず保持できるか | 保持する。referral_chain.csvの佐藤次郎→山田太郎により、山田太郎→鈴木花子→佐藤次郎→山田太郎という循環が生じるが、`edge_list_projection`はこれをそのまま返す(無限ループ処理等は不要、単なるedgeの集合のため)。 |

## Projectionでの情報損失(必須要件: グラフProjectionは不可逆でよいが、何が失われるかは評価する)
`edge_list_projection`・`mermaid_flowchart`はいずれも実行のたびに`notes`(損失レポート)を返す。確認した損失は以下の通り。

- ノードキーはロール値の生文字列であり、同一性解決を行っていない(表記が同じでも別対象である可能性を区別しない)。
- edge/Mermaidの`attributes`はraw文字列のみを保持し、value presence(空欄/欠損の区別)は失われる。区別が必要な場合はRelation JSON本体(`ingest-network`の出力)を参照する必要がある。
- source/provenance(元のCSVの行・列位置)はedge_list/Mermaid出力には含まれない。
- Mermaidのedgeラベルは`relation_kind`のみで、属性値(introduced_at等)は表示しない。
- ロール値がempty/missing(起点、参加者不明)の行は、Mermaid上ではedgeを描画せず、存在する側のノードのみ登録する。「これは起点である」という情報自体はノードの見た目からは分からない。
- グラフProjectionからCSVへの逆変換は本タスクでは実装していない(必須要件ではないため)。

## Fixture
- `tests/fixtures/referral_chain.csv`: 連鎖(山田太郎→鈴木花子→佐藤次郎)、分岐(山田太郎→鈴木花子・高橋一郎)、合流(鈴木花子・高橋一郎→佐藤次郎)、循環(佐藤次郎→山田太郎)、空欄の起点(2件)、同一ペアの複数回紹介(日付・文脈違い)、表記が同じでも同一人物と確定できないケース(田中太郎が2つの文脈から紹介される)を含む。
- `tests/fixtures/contact_network.csv`: 複数sphere(山田太郎-鈴木花子がwork/community両方)、複数relationship種別(colleague/client/friend)、strength空欄、last_contact_at不明、組織がcontactになるケース(顧客A株式会社、株式会社ABC商事)、1つのcontactが複数のsubjectに接続(鈴木花子が山田太郎・高橋一郎双方のcontact)、同一事実に対する複数source(LinkedIn/名刺交換)を含む。**`sphere`・`relationship`列にはfriend/colleague/family等の主観的分類が含まれるため、ingest時にsource_labelとして宣言する(docs/19)。**

## CLI使用例
`--canonical-basis`は必須であり(docs/19、docs/99決定23)、省略時のデフォルトは存在しない。`--attribute`に明示的に列挙した列だけがCanonicalな`attribute`になり、それ以外の列(`relationship`/`sphere`を含む)は既定で`source_label`として保存される。

```bash
# 紹介関係CSV -> Relation表現(JSON)
python3 -m relproj ingest-network tests/fixtures/referral_chain.csv -o /tmp/referral.json \
    --relation-kind referral \
    --canonical-basis "各行は紹介という行為の記録であり、誰が確認しても同じ行を再現できる" \
    --role referrer=referrer --role referred=referred \
    --attribute introduced_at --attribute context --attribute referral_type --attribute status

# edge list / Mermaid(全体・中心指定)
python3 -m relproj project-network /tmp/referral.json --mode edges
python3 -m relproj project-network /tmp/referral.json --mode mermaid
python3 -m relproj project-network /tmp/referral.json --mode mermaid --center 鈴木花子

# 接触ネットワークCSV -> Relation表現(JSON)(relationship/sphereは--attributeに含めず、既定のsource_labelとする。docs/19)
python3 -m relproj ingest-network tests/fixtures/contact_network.csv -o /tmp/contact.json \
    --relation-kind contact \
    --canonical-basis "各行は営業記録・社内名簿等に残された接触の記録であり、誰が確認しても同じ行を再現できる" \
    --role subject=subject --role contact=contact \
    --attribute strength --attribute last_contact_at --attribute context --attribute source

# 中心を変えたhub-centered projection、任意の軸でのgrouped projection
python3 -m relproj project-network /tmp/contact.json --mode hub --center 鈴木花子
python3 -m relproj project-network /tmp/contact.json --mode grouped --by sphere
python3 -m relproj project-network /tmp/contact.json --mode grouped --by relationship

# CSVへのProjection(構造的往復性の確認)
python3 -m relproj project-network /tmp/contact.json --mode csv -o /tmp/contact_regen.csv
```

## 現在のモデルの到達段階(自己評価)
1. 人物属性CSV専用 → **脱している**(非人物fixture4種が既存パイプラインで無改造動作)
2. 任意CSV round-trip対応 → **到達**(属性表形式である限り、ドメインを問わず動作)
3. 2項Relation対応 → **到達**(RowRelationで役割付き2項関係を表現・往復・Projection可能)
4. role付きn項Relation対応 → **部分的に到達**。`RowRelation.fields`自体は3つ以上のroleを持てる構造になっており(`role_fields()`は任意個数を返す)、`hub_centered_projection`・`context_grouped_projection`もrole数を仮定していない。しかし`edge_list_projection`とMermaid生成は**2ロール限定**(役割がちょうど2つでないRelationは`notes`に記録した上でedge_listから除外する)。3ロール以上の関係(例: 「AがBをCに紹介した」のような三者関係)を試すfixtureは今回用意しておらず、未検証。
5. 同じRelation集合から複数Projectionを生成可能 → **到達**(edge list, Mermaid(全体/中心指定), hub-centered, context-grouped, CSV の5種を同一の`RowRelationDocument`から生成)

**不足している段階と次の最小変更**: 段階4を完全に満たすには、`edge_list_projection`のn項対応(3ロール以上のRelationを、ハイパーエッジとして表現するか、役割ペアの組み合わせへ分解するかを決める)が次の最小変更になる。ただし、この決定はデータ構造(どちらの表現が「正しい」n項Relationのedge表現か)に関わる思想的な選択であり、本タスクの範囲では確定させず、docs/16の未決事項として残す。
