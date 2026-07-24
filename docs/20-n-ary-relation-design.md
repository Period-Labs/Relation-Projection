# 3ロール以上のRelation(n項Relation)の設計検討

**本ドキュメントは設計検討のみであり、実装は含まない。** docs/18の5段階自己評価「段階4: role付きn項Relation対応 — 部分的に到達」で残した課題(`edge_list_projection`が2ロール限定であること)を掘り下げ、n項Relationをどう扱うべきかを具体例から検討する。関連する既存の議論はdocs/04(Relationの構造としての複数モデル案: 二項/n項/出来事/ハイパーグラフ)・docs/16(未決事項)・docs/18(RowRelationモデル)・docs/99決定7(Relationをedgeとして定義しない)。

> **更新(docs/22参照)**: 本ドキュメントのphantom tuple反例(2節)は、「独立した複数のpairwiseテーブルへ分割し、後からjoinで復元する」設計が一般に不可逆であるという結論としては撤回していない。しかし、そこから導いた「だから3ロール以上の出来事は常にn項Relation(全参加者を対等なroleとする案1)として保存すべき」という推奨(7節)は狭すぎた。docs/22で、「出来事に関わった全員」ではなく「出来事によって新しく成立・変化した関係」を核として保存し、他の参加者は同じレコードの属性(provenance)として残す、という、より一般的で情報損失のない第三の形を検討している。7節の推奨を読む前に、docs/22を参照すること。

## 1. 現在のpairwise(2ロール)前提が壊れる具体例

以下6例を検討対象とする。いずれも「参加者が3人以上、または参加者以外の構成要素が3つ以上、同時に成立する」関係である。

| 記号 | 例 | 参加者/構成要素 |
|---|---|---|
| A | AがBをCに紹介した | 紹介者A、被紹介者B、紹介先C |
| B | AがBへCを介して連絡した | 発信者A、受信者B、仲介者/経路C |
| C | AがOrganization XのProject YでRole Zを担当した | 人物A、組織X、プロジェクトY、役割Z |
| D | Person AがEvent EにRole Rで参加した | 人物A、イベントE、役割R |
| E | Object AがLocation LにTime Tで配置された | 対象A、場所L、時刻T |
| F | Transaction(buyer/seller/item/amount) | 買い手、売り手、品目、金額 |

これらを、現行の`RowRelation`(2ロール限定の`edge_list_projection`/`mermaid_flowchart`)へ無理に当てはめようとすると、次のいずれかを強いられる。

- ロールを2つだけ選び、残りを`attribute`に格下げする(例: 紹介者-被紹介者のみをロールとし、紹介先Cを属性にする)→ Cが「参加者」ではなく「付随情報」として扱われ、hub-centered projectionで検索できなくなる。
- 3つ以上の組を、2つずつのpairwise Relationへ機械的に分解する(A-B, B-C, A-Cのように)→ 次節で示す通り、これは**一般に不可逆**である。

## 2. なぜpairwise分解は一般に不可逆か(反例による証明)

「pairwiseへ分解した後から元の1つのRelationを一意に復元できるか」を検証する。結論から言うと、**できない場合がある**。関係代数における「非可逆分解(lossy decomposition)」と同型の問題である。

### 反例: Transaction(ケースF)

次の3件の取引が実際に起きたとする。

| Transaction | buyer | seller | item |
|---|---|---|---|
| T1 | Alice | Bob | Bike |
| T2 | Alice | Carol | Skis |
| T3 | Dave | Bob | Skis |

これをbuyer-seller, buyer-item, seller-itemの3つのpairwise Relationへ分解すると:

- buyer-seller: {Alice-Bob, Alice-Carol, Dave-Bob}
- buyer-item: {Alice-Bike, Alice-Skis, Dave-Skis}
- seller-item: {Bob-Bike, Carol-Skis, Bob-Skis}

このpairwise集合だけから元の3件を復元しようとすると、次の組み合わせが**すべて条件を満たしてしまう**。

- Alice-Bob-Bike: buyer-seller✓、buyer-item✓、seller-item✓ → 実在(T1)
- **Alice-Bob-Skis: buyer-seller✓、buyer-item✓、seller-item✓ → しかし実在しない(幻の取引)**
- Alice-Carol-Skis: 3条件とも✓ → 実在(T2)
- Dave-Bob-Skis: 3条件とも✓ → 実在(T3)

「Alice-Bob-Skis」は、3つのpairwise Relationのどれとも矛盾しないにもかかわらず、実際には一度も起きていない取引である。これが**幻のタプル(phantom tuple)**であり、pairwise分解が一般に非可逆であることの具体的な証明になっている。取引件数が2件以下、または参加者に重複がなければこの問題は起きないが、**現実のデータで参加者の重複が起きないことは期待できない**ため、この非可逆性は例外ではなく通常のリスクとして扱うべきである。

### 同じ問題は他の5例にも当てはまる

- **ケースA(紹介)**: 「AがBをCに紹介した」と「AがBをDに紹介した」の2件がある場合、pairwise分解(紹介者-被紹介者、被紹介者-紹介先)からは「AがBをCに紹介したのか、Dに紹介したのか」を一意に復元できない。
- **ケースB(仲介連絡)**: 複数の連絡において発信者・受信者・仲介者の組み合わせが変わると、同様の幻の組み合わせが生じる。
- **ケースD(イベント参加)**: 同じ人物が複数イベントに複数の役割で参加すると、"どのイベントでどの役割だったか"の対応が失われうる。

## 3. 3つの設計案の比較

### 案1: 単一のmulti-role Relation(n項Relationとしてそのまま保持)

1つの`RowRelation`が、2つに限らず任意個数の`role`フィールドを持つ。実は`relproj.model.RowRelation.role_fields()`は現在も**役割の個数を一切仮定していない**(2個であることを要求しているのは`edge_list_projection`と`mermaid_flowchart`だけであり、`ingest_network.csv_to_row_relations`の`role_columns`辞書も、`hub_centered_projection`も、任意個数のロールを問題なく扱える)。つまり**保存層(ingest)は既にn項対応済みであり、拡張が必要なのはProjection層(edge_list/Mermaid)だけ**である。

イメージ(正式なJSON Schemaではない、議論用の例示):

```json
{
  "relation_id": "rel-referral-000042",
  "relation_kind": "referral",
  "fields": [
    { "kind": "role", "name": "introducer", "value": { "raw": "A" } },
    { "kind": "role", "name": "introduced", "value": { "raw": "B" } },
    { "kind": "role", "name": "recipient",  "value": { "raw": "C" } },
    { "kind": "attribute", "name": "introduced_at", "value": { "raw": "2026-01-10" } }
  ]
}
```

### 案2: pairwise Relationへ分解する

`(introducer, introduced)`, `(introduced, recipient)`, `(introducer, recipient)`のような2項Relationへ分割して保存する。

### 案3: Event/Relation instanceを中間ノード化する(reification)

Relationのインスタンスそのものを参照可能な「点」として扱い、各ロールを「インスタンス→参加者」という2項関係として記録する。

```json
[
  { "kind": "role", "name": "instance", "value": {"raw": "rel-referral-000042"} }
]
```

具体的には、`instance_of: rel-referral-000042` のような役割を持つ2項Relationを、ロールの数だけ発行する(introducer→instance, introduced→instance, recipient→instance)。**実は、この「instance」は既存の`relation_id`をそのまま使い回せる。** つまり案3は、案1に対して「インスタンスIDを、他のRelationのロール値としても参照できるようにする」という拡張を加えたものであり、案1と対立する別設計ではなく、**案1の自然な発展形**である(4節で詳述)。

### 評価軸ごとの比較(ケース非依存の一般論)

| 評価軸 | 案1: 単一n項Relation | 案2: pairwiseへ分解 | 案3: Instance中間ノード化 |
|---|---|---|---|
| 原情報を失わないか | 保たれる | **一般に失われる**(2節の反例) | 保たれる |
| round-trip可能か | 可能(1行=1n項Relationとして素直) | 困難(pairwise化の際に元の行の対応をどこかに残さない限り、往復のたびに情報が失われる) | 可能(instance IDを介して) |
| roleの意味を保持できるか | 保持できる(role名を明示) | 部分的(pairごとのrelation_kindで役割自体は分かるが、"どの組み合わせが同時に成立していたか"は失われる) | 保持できる |
| 時間・provenanceを付与しやすいか | 容易(インスタンス単位で1つ) | 困難(同じ時刻をどのpairに帰属させるか曖昧、重複記録・不整合のリスク) | 容易(instanceに付与) |
| Projectionしやすいか | 概ね可能。hub/grouped Projectionは既にrole数を仮定しない設計だが、edge_list/Mermaidの拡張が必要 | pairwise表現自体は既存のedge_list/Mermaidにそのまま載るが、"元のn項"へ戻すProjectionは一般に不可能 | 可能(instanceをノードとして描くhyperedge表現、5節) |
| Relation-firstという思想と矛盾しないか | 矛盾しない(docs/04のn項案と整合) | **矛盾しうる**(6節で詳述) | 矛盾しない |
| Entityを不要に増やさないか | 増やさない | 増やさない(が、安全にするには結局instance IDを密輸することになり、実質的に案3を回りくどく再発明しがち) | 増やさない(instance IDは既存のrelation_idの延長であり、新しいEntity概念の導入ではない) |
| 将来的な分析で再解釈可能か | 可能(n項から必要な二者関係はいつでも導出できる) | **一般に不可能**(失われた組み合わせを後から復元できない) | 可能 |

**「原情報を失わないか」「round-trip可能か」「将来的な分析で再解釈可能か」の3軸すべてで、案2だけが構造的に不利であることが分かる。**

## 4. ケース別の推奨(1つに収束させすぎない)

すべてのケースを同じ扱いにすることは避け、**そもそも1つの原子的な出来事なのか、それとも独立して安定した複数の事実が便宜的に1行へ結合されているだけなのか**を、ケースごとに見極める。

| ケース | 推奨 | 理由 |
|---|---|---|
| A. 紹介(A→B、Cへ) | 案1(3ロール: introducer, introduced, recipient) | 紹介者・被紹介者・紹介先は同時に1つの出来事としてのみ意味を持ち、独立に安定した部分事実に分解できない(2節の反例と同型の問題が起きる)。 |
| B. 仲介連絡(A→B、C経由) | 案1(3ロール: sender, recipient, via) | 同上。ただし「CがBの正当な連絡経路である」という事実が独立に安定して記録できるなら、その部分だけ別のCanonical Relationとして切り出せる可能性がある(未決、docs/16)。 |
| C. 組織Xのプロジェクトyで役割Z | **構成的分解**(下記) | 「プロジェクトYは組織Xに属する」は人物Aの参加とは無関係に独立して安定した事実であり、「人物AはプロジェクトYで役割Zを担当した」とは別のCanonical Relationとして扱える。役割Zは参加者ではなく属性として扱うのが自然(5節の判定基準)。 |
| D. イベントEに役割Rで参加 | 案1寄りだが、実質は2ロール+属性 | 人物とイベントの2ロール+role属性(R)で表現できる。Rを軸にした横断検索(「speakerだった人を全員」)は`context_grouped_projection`で既にgroup_by対象にできるため、Rをロールにする必要性は薄い(5節)。 |
| E. 対象Aが場所Lに時刻Tで配置 | 拡張不要(既存の2ロール+属性で十分) | 場所と対象の2ロール+時刻属性で表現済み。「特定時点で場所Lに何があったか」はhub-centered projection(center=L)と時刻属性での絞り込みという、Projection層の拡張(docs/11の時間モデルと接続)で解決でき、n項化の必要はない。 |
| F. Transaction | 状況による(下記) | 単一品目・固定件数なら案1(buyer, seller, item を3ロール、amountを属性)。複数品目の注文のように参加者数が可変になりうるなら案3(取引インスタンスを共通のロール値として、buyer/seller/item×n をそれぞれ別行で記録)。 |

### ケースCの詳細: 「構成的分解」と「破壊的pairwise射影」の違い

ケースCは、一見3項関係(人物・組織・プロジェクト)に見えるが、**実際には独立して安定した2つの事実の結合**である。

1. 「プロジェクトYは組織Xに属する」── 誰がプロジェクトに参加しているかとは無関係に成立する、組織構造の事実。
2. 「人物AはプロジェクトYに役割Zで参加している」── 人物ごとに記録される、参加の事実。

この2つを別々のCanonical Relationとして保存することは、2節で示した「pairwise分解」とは**性質が異なる**。組織構造の事実は、複数の人物の参加記録から独立に、単独で真偽が定まり記録できる(=Grand Ruleのcanonical_basisを単独で持てる)。これに対し、2節の反例(buyer-seller, buyer-item, seller-item)は、どの部分も単独では元の取引を代表せず、組み合わせて初めて意味を持つ。

**判定基準**: ある多項関係を分解してよいかは、「参加者の数」ではなく、「分解後の各部分が、他の部分と無関係に独立した根拠(canonical_basis)を持ちうるか」で判断する。独立した根拠を持てるなら**構成的分解**(安全)、持てず組み合わせて初めて意味を成すなら、案1または案3を使う(pairwise分解は不可)。

### 「role」と「attribute」の境界(ケースC・Dで問題になった論点)

ケースC・Dでは、「役割Z/R」をロール(参加者)にすべきか属性にすべきかが曖昧になる。次を判定基準とする。

- その値が、**他の無関係なRelationにも参加者として再登場しうる、参照可能な対象**を指すなら → ロール(例: プロジェクトY、イベントE、組織Xは、他のRelationの参加者としても現れうる)。
- その値が、**この1つのRelationインスタンスの性質を記述するだけの修飾語**であり、それ自体が「参照される対象」として振る舞わないなら → 属性(例: 役割Z/Rという文字列は、"speakerという概念"を参照しているわけではなく、この参加という出来事の性質を述べているだけ)。
- 属性であっても、`context_grouped_projection`は任意の属性名でグルーピングできるため、「role=speakerだった人を全員知りたい」という要求は、ロール化しなくても満たせる(docs/18)。

## 5. Projection層での扱い(n項をどう可視化するか)

ストレージ層(案1、n項`RowRelation`)を採用した場合でも、**Mermaidのような2項関係を前提にした可視化**は素直には描けない。ここで案3の発想を、ストレージではなく**可視化専用の手法として**転用する。

具体的には、n項Relationのインスタンス(`relation_id`)自体を、Mermaid上では小さな中間ノード(ひし形や四角)として描画し、各ロールからその中間ノードへ、ロール名をラベルにした辺を引く(RDFにおけるreification、Property Graphにおける"reified relationship node"と同じ発想)。

```
flowchart LR
    A["A"] -->|introducer| I0(("紹介#42"))
    B["B"] -->|introduced| I0
    C["C"] -->|recipient| I0
```

この表現は、2項の`edge_list_projection`/`mermaid_flowchart`を大きく作り変えなくても、「roleが2つのときは直接矢印、3つ以上のときは中間ノード経由」という条件分岐で自然に拡張できる。**これは保存モデルの変更を伴わない、Projection関数の追加(将来の実装対象)である。**

## 6. なぜこの設計がRelation-Projectionの思想と整合するのか

### 6.1 Projectionの方向性と矛盾しない

docs/03・docs/06で確立した通り、Projectionは常に「情報源(Relation)→出力(表現)」という一方向であり、出力からは情報源の全体を復元できなくてよい(不可逆であってよい)。しかし、**情報源そのもの(Canonical Relation)が、後から生成される特定のProjectionと同程度にしか情報を持たない、というのは順序が逆**である。案2(pairwise分解を保存形式にする)は、まさにこの順序を逆転させている。「pairwise Relation」は、n項の事実を"参加者ペアだけ見る"という観点でのProjectionの一種にすぎない。それを情報源(保存形式)そのものにしてしまうと、"より広い観点でのProjection"を生成する能力を最初から失うことになる。案1・案3はn項の事実をそのまま保存するため、pairwiseな見方はいつでも(必要なペアを選び出すだけの)Projectionとして後から生成できる。**「保存は豊かに、Projectionは目的に応じて簡略化する」という本プロジェクトの一貫した方向性(docs/03の「Excel/CSV自体も一つのビューに過ぎない」という立場)に、案1・案3は沿っている。**

### 6.2 「Relationをedgeとして定義しない」という既存の決定と整合する

docs/99決定7は、Relationを「2つの確定したモノを結ぶ辺」として定義することを明示的に避けた。これは、関係づけられるモノが2つに固定されていること自体が、"モノの個別化が既に済んでいる"という前提を持ち込んでしまうためだった。**案2(強制的なpairwise分解)は、まさにこの前提を、n項の場面で再導入してしまう。** 3人以上が関わる1つの出来事を、無理やり2者間の辺の集合として記述することは、「関係は常に2点間に定義される」という、決定7が避けたはずの図式に逆戻りすることを意味する。案1(n項のまま保持)・案3(instanceを介した参照)は、参加者の数を先験的に固定しないため、この問題を再導入しない。

### 6.3 Entity・individuationの議論(docs/05)と整合する

案3で導入する「instance」(relation_id)は、docs/05が検討した「Relationの記録から事後的に立ち現れるEntityらしきもの」と同じ性質を持つ、**便宜的な参照点**(docs/05案5)である。これは「紹介#42」という出来事を、独立した実体(Entity)として主張するものではなく、単に「同じ出来事に属する複数のロールを束ねるための、記録内部の参照子」である(docs/05・docs/99決定17と同じ位置づけ)。したがって、Entityを不必要に増やすことにはならない。

## 7. 推奨: 採用すべき設計

> **この節はdocs/22によって更新されている。** 案1(n項として全参加者を対等roleにする)は「選択肢の1つ」に格下げされ、デフォルトの推奨は「核となる新しい関係を特定し、他の参加者は同じレコードの属性として残す」という形に変わった。以下は元の推奨として残すが、実際に採用する際はdocs/22の6節を先に読むこと。

1. **保存層は案1(n項`RowRelation`)をデフォルトとして採用する。** 既に`role_fields()`・`csv_to_row_relations`の`role_columns`はn項に対応しているため、大きな変更ではなく、**`edge_list_projection`と`mermaid_flowchart`の2ロール限定という制約を取り除く**ことが実装の中心になる(将来の実装タスク、本ドキュメントでは着手しない)。
2. **参加者の数が可変になりうる場合、または将来そのインスタンス自体が別のRelationから参照される可能性がある場合は、案3(instanceの参照子化)を、案1の自然な拡張として採用する。** relation_idを他のRelationのロール値として使えるようにする、という以上の新しい概念は導入しない。
3. **案2(pairwiseへの分解)は、n項の事実を保存形式として採用する用途では採用しない。** ただし、観測手段が本当にpairwiseな事実しか記録できない場合(そもそもn項の共起情報が観測不可能な場合)は例外であり、その場合はGrand Rule(docs/19)に従い、観測できた範囲(pairwiseな事実)だけを正直に記録する。これは「pairwiseへ分解した」のではなく「もともとpairwiseな事実しかCanonicalとして観測できなかった」という別の状況である。
4. **ロールと属性の境界は、「他のRelationからも参照されうる対象か」を基準に判断する(5節)。** 迷う場合は属性側に寄せ、必要になった時点でロールへ格上げする(属性→ロールへの移行は、`context_grouped_projection`で代替できないと分かった時点で行えばよく、逆(ロール→属性)より安全)。
5. **見かけ上n項に見えるが、実際には独立して安定した複数の事実が結合されているだけのケース(ケースC)は、pairwise分解ではなく構成的分解(4節)を行う。** これは情報損失を伴わない。

## 未着手のまま残ること(docs/16へ反映)

- `edge_list_projection`/`mermaid_flowchart`のn項対応(hyperedge描画)の実装そのもの。
- ロールの値として他のRelationの`relation_id`を参照する場合の、判別方法(命名規則にするか、明示的なマーカーを設けるか)。
- ケースB(仲介連絡)における「経路の正当性」を独立したCanonical Relationとして切り出せるかどうかの検討。
- ケースFのような可変個数の参加者(複数品目の注文)を、案1(固定n項)と案3(可変・instance参照)のどちらで扱うかを実データで検証すること。
