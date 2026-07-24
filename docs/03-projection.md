# Projectionとは何か

## 定義
> Projection(射影)とは、ある情報源(Relation・Resolution、または既存の表現)から、特定の観点(Viewpoint)に基づいて情報の一部を選択・変形し、別の表現を導出する、方向性を持った操作である。

関係代数における射影(π: 属性の部分集合を選び出す操作)から着想を得ているが、本プロジェクトではより広く「ある表現から別の表現を導く操作全般」を指す言葉として使う(ただしdocs/06で述べる条件を満たすものに限る)。関係代数のπそのものと同一視するものではない(docs/04)。

Projectionは単なるフォーマット変換ではない。同じRelation群から、異なる観点に基づいて、まったく異なる形の表現を生成できる。

```
Relation / Resolution 群
     ├──Projection(観点: 名簿)────────▶ Excel名簿
     ├──Projection(観点: 組織構造)────▶ 組織図
     ├──Projection(観点: 連絡)────────▶ 連絡先一覧
     └──Projection(観点: 特定時点)────▶ 特定時点の所属者一覧
```

Excel/CSV自体も、最初から存在する唯一の真実ではなく、Relation群を特定の行列構造へ投影した一つのビューに過ぎない、と捉える。

## Projectionを定義するための要素(拡張)
Projectionを厳密に定義するには、少なくとも次の要素を明示する必要がある。

| 要素 | 説明 | 名簿PoCでの例 |
|---|---|---|
| source | 何を情報源とするか | 取り込み済みのRelation群、または特定のResolution結果 |
| target | 生成する表現の形式 | CSV、Excelシート、組織図 |
| viewpoint | 何のためにこのProjectionを行うか | 「連絡先一覧用」「特定時点の所属確認用」 |
| selection | どのRelation/属性を対象に含めるか | `named_as` と `member_of` のみを含め、`identified_as` は除く |
| ordering | 出力の行・列の並び順をどう決めるか | 取り込み順を保持する/氏名の五十音順に並べ替える(docs/99決定6) |
| grouping | 出力をどう束ねるか | 所属部署ごとに行をグループ化する |
| naming | 出力の列名・ラベルをどう決めるか | `named_as` 関係を「氏名」という列名にマッピングする |
| formatting | 値の表記形式 | 日付をYYYY-MM-DD形式にする、全角/半角の統一 |
| omission | 意図的に何を省くか、その理由の記録 | 今回のProjectionではメールアドレスを省略する |
| aggregation | 複数のRelation/行を1つにまとめる操作の有無とルール | 複数の所属履歴から最新の所属だけを表示する |
| context | 出力に付随する文脈情報をどう扱うか | ファイル名・シート名・注記をどこまで引き継ぐか |
| time | どの時点のRelationを対象とするか(docs/11) | 「現在」の所属だけを出力する/特定日付時点のスナップショットを出力する |
| reversibility | このProjectionが、docs/07の各レベルでどこまで可逆かの宣言 | 「value-levelまでは可逆、identity-levelは保証しない」等 |
| information loss | 何が失われるかの明示的な記録(docs/07の損失記録モデルと接続) | 「表記ゆれは正規化により失われる」 |
| provenance | 出力の各要素が、どのSource Record/Observation/Interpretation/Relationに由来するかの追跡情報 | 出力セル1つ1つに、由来するRelationのIDを紐づける |

観点(viewpoint)を欠いたまま「AをBに変換する」とだけ言う変換は、本プロジェクトの意味でのProjectionとしては未定義である(何を保存し何を捨てるかの判断基準がない)。

## Projectionの性質
- **方向性 (Directionality)**: 常に「どこから」「どこへ」が定まる。
- **選択性 (Selectivity)**: 通常、情報の一部だけを反映する。
- **決定性 (Determinism)**: 同じ情報源・同じ観点・同じ規則であれば、常に同じ出力になる(docs/06、docs/99決定2)。
- **合成可能性 (Composability)**: あるProjectionの出力を、別のProjectionの情報源として使うことができる(A→B→C)。厳密なモデル化は今後の課題(docs/10)。

## Projectionではないもの(境界線)
| 操作 | Projectionと呼ばない理由 |
|---|---|
| ゼロから新しい情報を作る(創作、推測、生成) | 情報源に還元できない情報を含むため(docs/06条件2) |
| 非決定的な要約・生成(例: LLMによる要約) | 同じ入力から毎回同じ出力が保証されない |
| 情報源が存在しない変換(観点が不明な自由変形) | Source/Viewpointを欠くため |

なお、Resolutionによって事後的に立ち現れる「Entityらしきまとまり」をProjectionが可視化する場合(docs/05案4)、それが「新しい情報の創出」なのか「潜在していた構造の可視化」なのかという境界線は自明ではない。この論点はdocs/15(問い12)で扱う。
