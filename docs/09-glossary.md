# 用語集

## 基本概念
| 用語 | 定義 | 関連 |
|---|---|---|
| Relation(関係) | 複数の要素間の対応づけを、表現形式に依存せず捉えた構造的事実。直接観測不可能。グラフのedgeと同一視しない。 | docs/04 |
| Projection(射影) | ある情報源から、特定の観点に基づき情報の一部を選択・変形して別の表現を導く、方向性を持つ操作。 | docs/03, docs/06 |
| Entity(実体) | 同一性(identity)を持つと"みなされる"主体。最初から自明な実体として置かず、関係の束から立ち現れる可能性を検討する。 | docs/05 |
| 表現 (Representation) | 情報が実際に観測・保存される具体的な形。Excel/CSV名簿、テーブル、JSON、画面、文書等。 | docs/02 |
| 観点 (Viewpoint) | Projectionにおいて、何を保存し何を捨てるかを決める目的・立場。 | docs/03 |

## パイプライン(docs/02, docs/12)
| 用語 | 定義 | 関連 |
|---|---|---|
| Source Record | 入力された記録そのもの。改変・解釈を加える前の原本の状態。 | docs/02, docs/12 |
| Observation | Source Recordから切り出した、個別の事実の単位。まだ意味づけしない。 | docs/02, docs/12 |
| Interpretation | Observationに与えられる意味づけ。複数ありえ、後から変更・追加されうる。 | docs/02, docs/12 |
| Resolution | 複数のRelationが同一の対象へ収束していると推定する処理・その結果。 | docs/02, docs/05 |
| Confidence(確信度) | ある解釈・Resolutionがどの程度確からしいかを表す度合い。 | docs/12 |
| Provenance(由来情報) | 出力の各要素が、どのSource Record/Observation/Interpretation/Relationに由来するかの追跡情報。 | docs/03, docs/12 |
| Unresolved Relation(未知のRelation) | 型や参照先が未確定なまま、raw valueを保持して記録されるRelation。 | docs/12 |

## Projectionの構成要素(docs/03)
source, target, viewpoint, selection, ordering, grouping, naming, formatting, omission, aggregation, context, time, reversibility, information loss, provenance ── 各語の定義はdocs/03の表を参照。

## 可逆性(docs/07)
| 用語 | 定義 |
|---|---|
| 可逆性 (Reversibility) | あるProjectionの結果から、情報源を復元できる度合い。byte/syntax/structural/value/identity/contextual/semantic/operationalの8レベルで個別に判定する。 |
| byte-level | バイト列としての完全一致。 |
| syntax-level | 構文的形式の一致(区切り文字、クォート規則等)。 |
| structural-level | データ構造(行数・列数・型・並び順)の一致。 |
| value-level | 個々の値の論理的な一致。 |
| identity-level | 同じ対象(Resolution結果)を指し示していると判定できるか。 |
| contextual-level | ファイル名・記録者・取得時点等の文脈情報の一致。 |
| semantic-level | 人が読んだときの意味・解釈の一致。 |
| operational-level | この表現を用いた業務・処理の結果が変わらないか。 |
| 完全可逆 (Lossless) | 各レベルにおいて、出力から情報源を完全に復元できる性質。 |
| 部分可逆 (Partially Reversible) | 完全な復元はできないが、意味的に等価な形で復元できる性質。 |
| 不可逆 (Irreversible / Lossy) | 出力から情報源を復元できない性質。 |

## 時間(docs/11)
| 用語 | 定義 |
|---|---|
| 成立時間 (Valid Time) | Relationが現実において成立していた期間。 |
| 記録時間 (Recorded Time) | Source Recordが作成・記入された時点。 |
| 解釈時間 (Interpreted Time) | Interpretationが与えられた時点。 |
| 登録時間 (System Entry Time) | RelationまたはResolutionがシステムへ登録された時点。 |
| 投影生成時間 (Projection Time) | Projectionが実行され、出力が生成された時点。 |

## Entity・識別子(docs/05)
| 用語 | 定義 |
|---|---|
| 実体説 (Substance View) | Entityが属性や関係とは独立に存在する主語であるという考え方。 |
| 束説 (Bundle View) | Entityが独立した実体ではなく、複数のRelationが安定して繰り返し結びつくことで事後的に立ち現れる、という考え方。 |
| 個体化 (Individuation) | ある対応づけの束から、1つの区別可能な"モノ"として立ち現れること。 |
| 世界内識別ID (World-identifying ID) | 現実世界の識別体系に対応するID(社員番号等)。 |
| 内部参照ID (Internal reference ID) | Relationの記述同士を結びつけるための、記録内部限定の参照子。 |
| 一時ID (Transient projection ID) | 1回のProjection処理の中でだけ意味を持つ、使い捨ての参照子。 |
| 外部付与ID (Externally supplied ID) | 他システムが発行し、そのまま受け取るだけのID。 |
| 表示名 (Human-facing display label) | 識別のためというより、人が読んで理解するための表示用の名前。 |

## 理論・議論(docs/04, docs/15)
| 用語 | 定義 |
|---|---|
| n項関係 (n-ary relation) | 3つ以上の参加者を同時に持つ関係。 |
| ハイパーグラフ (Hypergraph) | 1つの辺が任意個数の頂点を同時に結びつけるグラフ構造。 |
| 反証可能性 (Falsifiability) | ある仮説が、原理的にどのような観測によって誤りだと示されうるかが明示されていること。 |
| 無限後退 (Infinite Regress) | ある概念を説明するために、同種の概念を無限に必要としてしまう論理的問題(ブラッドリーの後退論法)。 |
| Source of Truth(情報源の真正性) | ある情報について、最も権威があり、他が派生元とみなすべき表現(またはRelation)。 |
