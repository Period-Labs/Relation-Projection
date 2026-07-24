# Canonical Relation設計原則(Grand Rule)

本ドキュメントは、「Relationとして何を保存してよいか」という基準を定める。これまでのドキュメント(docs/04〜docs/18)がRelationという概念そのものの位置づけを扱ってきたのに対し、本ドキュメントは一段具体的に、**保存対象(Canonical Relation)の境界線**を定める。

## Grand Rule

> **Canonical Relationには、客観的に観測・記録・検証可能な関係のみを記述する。**
> ここでいう客観とは、**「異なる観測者が、同じ根拠から同じRelationを記録できる」**ことを意味する。これは真実性の基準ではなく、記録可能性・観測可能性の基準である。

「真実かどうか」は本プロジェクトの検証対象ではない(docs/04・docs/15で述べた通り、本プロジェクトはそもそも存在論的な確からしさを主張しない)。基準にするのは「観測者を入れ替えても、同じ手続きで同じ記録に到達できるか」という、記録の**再現可能性**である。

## なぜ客観Relationだけを保存するのか

- **異なる観測者が一致する。** 「AがBを紹介した」「AとBが同じイベントに参加した」「AがBへメッセージを送信した」は、ログや記録を見れば、誰が確認しても同じ結論に至る。「AとBはfriendである」は、AとBのどちらに聞くか、いつ聞くかによって答えが変わりうる。
- **記録の安定性が担保できる。** 客観的な事実の記録は、記録した時点の手続きさえ分かれば、後から誰でも検証できる。主観的な分類は、検証の手続き自体が存在しない。
- **decision20(docs/99)で述べた通り**、この基準は「真実性」でも「情報源の権威」でもなく、あくまで記録の再現可能性という形式的な基準である。

## なぜfriend等を保存しないのか

friend, family, colleague, trusted, close, important, VIP, influencer, mentor, enemy、およびこれらに類する社会的・文化的・心理的概念全般をCanonical Relationとして保存しない理由は、次の通りである。

1. **時代によって概念が変化する。** 「trusted」の意味も基準も、10年後には変わっているかもしれない。
2. **文化によって意味が異なる。** 「family」に含まれる範囲は、文化・制度によって異なる。
3. **人によって定義が異なる。** 「close」だと思っている距離感は、当人同士でも一致するとは限らない。
4. **相互である保証がない。** AがBをfriendだと思っていても、BがAをfriendだと思っているとは限らない。
5. **観測できる事実ではなく解釈である。** 「同じ部署である」は観測できる。「colleagueとして親しい」は解釈である。

これらはいずれも、Grand Ruleの「異なる観測者が同じ根拠から同じRelationを記録できる」という基準を満たさない。

## 保存する/しないものの具体例

| 保存する(Canonical Relation) | 保存しない(source_labelとしてのみ保持) |
|---|---|
| 紹介した(referred) | friend |
| 同じコミュニティに所属した | family |
| 同じイベントに参加した | colleague |
| 同じグループに属した | trusted |
| メッセージを送信した | close |
| 会議へ参加した | important |
| ドキュメントを編集した | VIP |
| ラベルを付与した | influencer |
| フォローした | mentor / enemy |

右列の語がRelationとして保存されないのは、それらが「〜という行為が行われた」という事実ではなく、「〜という関係性だと(誰かが)判断した」という解釈だからである。左列はすべて、行為・出来事として記述できる。

## source_label: 入力元の分類を、Canonical化せずに保持する

入力データにfriend等の語が存在する場合、それを無視したり、勝手に近い概念へ変換したりはしない。**「入力元がそのように分類していた」という事実そのものを保存する。**

実装上は、`RelationField.kind`に`"source_label"`という種別を設けた(`"role"` / `"attribute"`に加える第三の種別、docs/18の`RowRelation`モデルの拡張)。

```json
{
  "kind": "source_label",
  "name": "relationship",
  "value": { "raw": "friend", "presence": "present" },
  "source": { "document": "contact_network.csv", "row": 7, "column_name": "relationship", ... }
}
```

`source_label`は「friendへ変換されたRelation」ではない。「入力元(社内名簿・営業記録等)が、この関係を"friend"という語で分類していた」という、入力元についての客観的な事実(=そのソースがそう言った、という記録)である。これは記録可能・検証可能(そのCSVを開けば誰でも確認できる)なので、Grand Ruleと矛盾しない。

`source_label`とみなす列は、`role_columns`と同様に**呼び出し側が明示的に宣言する**(`csv_to_row_relations`の`source_label_columns`引数、docs/99決定21)。値の内容を自動スキャンして勝手に再分類することはしない。それは「入力値を暗黙に解釈しない」という実装方針そのものへの違反になるためである(docs/99決定21)。

代わりに、`relproj/canonical_policy.py`が**警告専用**の安全網を提供する。`source_label`として宣言されていない`attribute`の値が、あらかじめ列挙した用語(banned list)に一致した場合、警告を出す(自動修正はしない)。`ingest-network` CLIはこの警告を標準エラー出力に表示する。

## なぜInterpretationを分離するのか

`source_label`は、Canonical Relationとも、単なる無視すべきノイズとも異なる、第三の扱いを必要とする。

- Canonical Relationとして扱うと、friendという主観的判断を、あたかも客観的事実であるかのように保存してしまう。
- 無視すると、「入力元がそう分類していた」という、それ自体は客観的に検証可能な事実(=そのCSVにそう書いてあった)を失ってしまう。docs/12の「未知のRelationも捨てない」という方針にも反する。

`source_label`という第三の区分は、「これは入力元の主張であり、システムの主張ではない」という立場を、データ構造そのもので表現する。これはdocs/12のSource Record/Observation/Interpretationの分離と同じ発想である。「friend」は、入力元にとってのInterpretationの結果であり、本システムにとってのCanonical Relationではない。

## Interpretation / Analysis / Projectionとしてのfriend

friend等の語そのものは保存しないが、それに関する**分析(Analysis)**や**Projection**を生成することは妨げない。

- 同じコミュニティへの参加、同じ小グループへの帰属、紹介履歴、共同参加、接触履歴などの**客観的なRelationを組み合わせて**、「friendらしい」という分析結果を導出することはできる。
- これは`relproj/analysis.py`の`co_occurrence_analysis`として実装した。この関数は、複数のRowRelationDocument(紹介・接触等)を横断して、指定した2者を結ぶ客観的なRelationだけを集計する。**`source_label`の値(friend等)は一切参照しない** — 集計はロール(参加者)の一致だけを根拠にしており、attribute/source_labelの中身は見ない。
- 出力は必ず`"kind": "analysis"`というタグを持ち、「これはCanonical Relationではない」という注記を含む。この結果を保存モデル(RowRelationDocument)へ書き戻す経路は実装していない。

```
Canonical Relation群(referral, contact 等の客観的事実)
     ↓ Analysis(co_occurrence_analysis)
「AとBの間に、これだけの客観的Relationが存在する」という分析結果
     ↓ (人間の判断)
「friendらしい」という解釈 ※ここはシステムが断定しない
```

## 対称性について

friend等の主観的分類は、対称なRelationとして扱わない。AがBをfriendと認識していても、B→Aを自動生成することはない。

- `RowRelation`はCSVの1行から生成され、行に存在しない関係を追加で生成する経路はコード上どこにも存在しない(`csv_to_row_relations`は入力行数と生成Relation数が常に一致する)。
- `source_label`の値がfriendであっても、逆方向のRelation(B→A)が自動生成されないことをテストで確認している(`tests/test_canonical_policy.py`の`test_a_to_b_friend_label_does_not_create_b_to_a`)。
- 相互性(両方向とも記録されていること)が必要な場合は、入力データ自身が両方向を別々の行として記録するか、Projection(Analysis)側で「A→BとB→Aの両方が記録されているか」を確認する形で表現する。保存モデル側が推測で補うことはない。

## 将来概念が変化しても保存モデルが壊れない理由

- Canonical Relationのvocabulary(`relation_kind`: referral, contact等)は、社会的合意ではなく観測可能な行為を指すため、比較的安定している。「紹介する」という行為の定義は、10年後も大きくは変わらない。
- 一方、`source_label`に入る語彙(friend, trusted, VIP等)は変化する可能性が高いが、これらはそもそも**スキーマに組み込まれていない**。`source_label`は任意の文字列を受け入れる自由記述であり、「trustedという概念が使われなくなった」としても、モデル自体(`RelationField.kind == "source_label"`という構造)は何も変更を必要としない。
- banned list(`NON_CANONICAL_LABEL_TERMS`)自体も、docs/99決定21で述べた通り「警告のための例示」であり、モデルの構造とは独立している。将来語彙が増減しても、リストを更新するだけで済み、既存の保存データの意味やスキーマは変わらない。
- 逆に、もしfriend等をCanonical Relationの型として直接スキーマに組み込んでいた場合、社会的概念が変化するたびにスキーマ移行が必要になっていたはずである。この設計はそれを避けている。

## セルフレビュー: Canonical RelationとInterpretation/Analysis/Projectionは完全に分離できているか

### 分離できている点
- `RelationField.kind`が`role`/`attribute`/`source_label`を明確に区別し、JSON上でも区別が可視化される(`source_labels`は`attributes`と別のキーで出力される、`edge_list_projection`・`hub_centered_projection`)。
- `relation_kind`(referral, contact)がbanned listに一致しないことを、両fixtureで機械的に検証している(`test_no_fixture_stores_a_subjective_relation_kind`)。
- Mermaid・edge listのラベルには`relation_kind`のみが使われ、`source_label`の値が可視化のラベルとして描画されることはない(`test_full_contact_network_mermaid_never_shows_banned_terms`で回帰確認)。
- `co_occurrence_analysis`は`source_label`の値を一切読まず、結果に`"kind": "analysis"`という明示的なタグを付け、保存モデルへの書き戻し経路を持たない。
- 対称性の自動生成がないことをテストで確認済み。

### 残課題
1. **境界的な値の扱いが未確定(docs/99決定22, docs/16)。** `referral_type`(professional/personal/business)のような、社会的分類ではないが人による分類ではある値を、`source_label`とすべきかattributeのままとすべきかの一般原則がない。現状はbanned listに文字列一致するかどうかという、かなり粗い基準に依存している。
2. **banned listは例示であり、網羅的ではない。** `warn_uncategorized_subjective_terms`は例示リストにない主観的表現(例: "頼れる"、"苦手"、"仲が良い")を検出できない。これは意図的な設計(値の意味を推測しない)の裏返しでもあるが、実務上は列単位の宣言(`source_label_columns`)を徹底する運用がなければ、見落としを防げない。
3. **`source_label`をgroup_by対象にできる設計(`context_grouped_projection`)は、便利さと引き換えに、"friendでグルーピングする"という行為自体が主観的分類を軸にした分析であるという自覚を、呼び出し側に要求する。** 出力に`matched_field_kind`を含めて区別可能にはしたが、呼び出し側がその意味を無視して扱うことは防げない。
4. **`co_occurrence_analysis`はまだ非常に単純(2者間の客観的Relationの単純カウント)である。** docs/19が例示する「同じコミュニティ」「興味の近さ」等の信号を組み合わせた、より豊かな分析は未実装(docs/16)。
5. **`source_label`同士の意味的な重複や矛盾(例: 同じペアに"friend"と"colleague"が同時に記録されている)をどう扱うかは未検討。** これもCanonical化しない前提であれば、単に両方保存すればよいだけだが、Analysisで組み合わせる際の扱いは今後の課題。

これらはいずれも、Canonical Relationの保存モデル自体を揺るがす問題ではなく、Analysis/Projection側の高度化・運用の徹底に関する課題として、docs/16に記録する。
