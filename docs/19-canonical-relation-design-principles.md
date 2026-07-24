# Canonical Relation設計原則(Grand Rule)

本ドキュメントは、「Relationとして何を保存してよいか」という基準を定める。これまでのドキュメント(docs/04〜docs/18)がRelationという概念そのものの位置づけを扱ってきたのに対し、本ドキュメントは一段具体的に、**保存対象(Canonical Relation)の境界線**を定める。

> **重要**: Grand Ruleは「特定の語(friend等)を禁止するルール」ではない。特定語の列挙(banned list)は、あくまで補助的なlint(助言)であり、Canonical Relationの成立条件を決める主要ロジックではない。主要ロジックは、次に述べる**positive rule**(積極的な根拠づけ)である(docs/99決定23)。

## Grand Rule

> **Canonical Relationには、客観的に観測・記録・検証可能な関係のみを記述する。**
> ここでいう客観とは、**「異なる観測者が、同じ根拠から同じRelationを記録できる」**ことを意味する。これは真実性の基準ではなく、記録可能性・観測可能性の基準である。

「真実かどうか」は本プロジェクトの検証対象ではない(docs/04・docs/15で述べた通り、本プロジェクトはそもそも存在論的な確からしさを主張しない)。基準にするのは「観測者を入れ替えても、同じ手続きで同じ記録に到達できるか」という、記録の**再現可能性**である。

## Canonical性はpositive ruleで判定する(blacklistではない)

「このRelationは客観的に観測・記録・検証可能な関係としてCanonicalに置ける根拠があるか」を問う。この根拠は、コードが値を検査して自動判定するものではなく、**呼び出し側が明示的に述べる**ものである。実装上は次の2段階のゲートになっている(docs/99決定23)。

1. **`relation_kind`レベル**: `csv_to_row_relations`は`canonical_basis`という**必須**の引数を要求する。「なぜこのrelation_kindが客観的に記録可能と言えるか」を述べる短い説明文であり、これを渡さない限りRelation表現は生成できない。

   ```python
   csv_to_row_relations(
       "contact_network.csv",
       relation_kind="contact",
       canonical_basis=(
           "各行は営業記録・社内名簿等に残された接触の記録であり、"
           "誰が確認しても同じ行を再現できる"
       ),
       role_columns={"subject": "subject", "contact": "contact"},
       attribute_columns={"strength", "last_contact_at", "context", "source"},
   )
   ```

2. **列(field)レベル**: 列を`attribute`(Canonicalな事実)として扱うには、`attribute_columns`への**明示的な列挙**が必要である。列挙されなかった列は、値が何であれ(banned listに一致してもしなくても)、既定で`source_label`になる。

この設計の要点は、**「Canonicalである」ことが常に積極的な宣言によって成立し、「blacklistに一致しなかったから」という消極的な理由でCanonicalになることが構造的にありえない**、という点である。banned listにない未知の主観概念(例: 将来登場する新しい社会的分類語)が紛れ込んでも、それが`attribute_columns`に明示的に列挙されない限りCanonicalにはならない。

## banned listの位置づけ(lintであり、ゲートではない)

`relproj/canonical_policy.py`の`NON_CANONICAL_LABEL_TERMS`(friend, family, colleague, trusted, close, important, VIP, influencer, mentor, enemy)は、次の2つの**助言専用**の関数でのみ使われる。

- `lint_relation_kind_for_known_terms`: `relation_kind`や`canonical_basis`の文言にこれらの語が含まれていたら、再考を促すヒントを返す。
- `lint_attribute_fields_for_known_terms`: `attribute_columns`へ昇格させた列の値がこれらの語を含んでいたら、「本当にCanonicalとして扱ってよいか再確認してほしい」というヒントを返す。

いずれも**自動修正はしない**。また、次の2点を明確にしておく。

- **これらの関数が何も返さない(`[]`)ことは、客観性が証明されたことを意味しない。** 単に、この小さな例示リストに一致する語が見つからなかっただけである(`tests/test_canonical_policy.py`の`test_lint_does_not_prove_correctness`で明示的に確認している: "priority-high"のような、banned listに一致しない値をattributeへ昇格させても、lintは何も警告しない)。
- **これらの関数が何かを返すことも、自動的な却下を意味しない。** 人間が`canonical_basis`を読み返し、判断するためのヒントである。

## なぜ客観Relationだけを保存するのか

- **異なる観測者が一致する。** 「AがBを紹介した」「AとBが同じイベントに参加した」「AがBへメッセージを送信した」は、ログや記録を見れば、誰が確認しても同じ結論に至る。「AとBはfriendである」は、AとBのどちらに聞くか、いつ聞くかによって答えが変わりうる。
- **記録の安定性が担保できる。** 客観的な事実の記録は、記録した時点の手続きさえ分かれば、後から誰でも検証できる。主観的な分類は、検証の手続き自体が存在しない。
- **docs/99決定20で述べた通り**、この基準は「真実性」でも「情報源の権威」でもなく、あくまで記録の再現可能性という形式的な基準である。

## なぜfriend等をそのままCanonical化しないのか(例示であり、これが判定基準そのものではない)

friend, family, colleague, trusted, close, important, VIP, influencer, mentor, enemyのような語は、次の理由でGrand Rule(異なる観測者が同じ根拠から同じRelationを記録できる)を満たしにくい**典型例**である。

1. **時代によって概念が変化する。** 「trusted」の意味も基準も、10年後には変わっているかもしれない。
2. **文化によって意味が異なる。** 「family」に含まれる範囲は、文化・制度によって異なる。
3. **人によって定義が異なる。** 「close」だと思っている距離感は、当人同士でも一致するとは限らない。
4. **相互である保証がない。** AがBをfriendだと思っていても、BがAをfriendだと思っているとは限らない。
5. **観測できる事実ではなく解釈である。** 「同じ部署である」は観測できる。「colleagueとして親しい」は解釈である。

ただし、これらはあくまで「Grand Ruleを満たさない典型例」であり、**このリストに載っていない語なら自動的にCanonical化してよい、という意味ではない**。判定の主体はあくまで`canonical_basis`という積極的な説明であり、リストとの照合ではない。

## 保存する/しないものの具体例

| 保存する(Canonical Relation、`canonical_basis`で正当化) | 保存しない(source_labelとしてのみ保持) |
|---|---|
| 紹介した(referred) | friend |
| 同じコミュニティに所属した | family |
| 同じイベントに参加した | colleague |
| 同じグループに属した | trusted / VIP / important |
| メッセージを送信した | active(観測手段が明示されない限り) |
| 会議へ参加した | enterprise, segment-A, priority-high(同上) |
| ドキュメントを編集した | influencer / mentor / enemy |
| ラベルを付与した | (canonical_basisが与えられていない、あらゆる分類・名称・状態) |

右列は「主観的だから」という理由だけでsource_labelなのではない。**`attribute_columns`への昇格と、それを正当化する`canonical_basis`が与えられていない**ため、既定でsource_labelになっている、というだけである。"active"や"enterprise"のような一見客観的・実務的な語であっても、根拠が示されない限り同じ扱いになる。

## source_label: 「Canonical未昇格の表現」全般を保持する場所

source_labelは、**主観的・社会的な分類専用の入れ物ではない**。正しい定義は次の通りである。

> **source_labelとは、Source上で対象に付与されていた分類・名称・状態等であり、Canonical Relationへ昇格していない表現である。**

例: `friend`, `VIP`, `active`, `enterprise`, `priority-high`, `segment-A` は、いずれも同等にsource_labelになりうる。これらが客観的か主観的かを**ingest時に判定する必要はない**。重要なのは、「sourceにそう記述されていたという事実」と「世界についてCanonical Relationとして成立すること」を分離することであり、前者(source_label)は常に保持し、後者(attribute)への昇格は常に明示的な行為として扱う。

実装上は、`RelationField.kind`に`"source_label"`という種別を設けている(`"role"` / `"attribute"`に加える第三の種別、docs/18の`RowRelation`モデルの拡張)。

```json
{
  "kind": "source_label",
  "name": "relationship",
  "value": { "raw": "friend", "presence": "present" },
  "source": { "document": "contact_network.csv", "row": 7, "column_name": "relationship", ... }
}
```

`source_label`は「friendへ変換されたRelation」ではない。「入力元(社内名簿・営業記録等)が、この関係を"friend"という語で分類していた」という、入力元についての客観的な事実(=そのソースがそう言った、という記録)である。これは記録可能・検証可能(そのCSVを開けば誰でも確認できる)なので、Grand Ruleと矛盾しない。"active"や"segment-A"のような、一見中立的な分類についても同じことが言える — 「sourceがそう分類していた」という事実は保持するが、それが世界について常に正しいCanonicalな事実だとは主張しない。

## なぜInterpretationを分離するのか

source_labelは、Canonical Relationとも、単なる無視すべきノイズとも異なる、第三の扱いを必要とする。

- Canonical Relationとして扱うと、根拠のない分類を、あたかも客観的事実であるかのように保存してしまう。
- 無視すると、「入力元がそう分類していた」という、それ自体は客観的に検証可能な事実(=そのCSVにそう書いてあった)を失ってしまう。docs/12の「未知のRelationも捨てない」という方針にも反する。

source_labelという第三の区分は、「これは入力元の主張であり、システムの主張ではない」という立場を、データ構造そのもので表現する。これはdocs/12のSource Record/Observation/Interpretationの分離と同じ発想である。source_labelは、入力元にとってのInterpretationの結果であり、本システムにとってのCanonical Relationではない。

## Interpretation / Analysis / Projectionとしてのfriend(実験的・参考実装)

friend等の語そのものは保存しないが、それに関する**分析(Analysis)**や**Projection**を生成することは妨げない。

> **この節で説明する`co_occurrence_analysis`/`analyze-pair`は、実験的・参考実装であり、名簿PoCの中心機能ではない。** 本PoCの中心的な検証対象は、あくまでCSV↔Relationの往復可逆性(docs/07, docs/14)と、Canonical/非Canonicalの分離(本ドキュメント)である。Analysisは、その分離が実際に機能することを示す一例として実装したに過ぎず、Canonical modelの一部でもなければ、今後の開発の主軸でもない。

- 同じコミュニティへの参加、同じ小グループへの帰属、紹介履歴、共同参加、接触履歴などの**客観的なRelationを組み合わせて**、「friendらしい」という分析結果を導出することはできる。
- これは`relproj/analysis.py`の`co_occurrence_analysis`として実装した(CLI: `analyze-pair`)。この関数は、複数のRowRelationDocument(紹介・接触等)を横断して、指定した2者を結ぶ客観的なRelationだけを集計する。**source_labelの値(friend等)は一切参照しない** — 集計はロール(参加者)の一致だけを根拠にしており、attribute/source_labelの中身は見ない。
- 出力は必ず`"kind": "analysis"`というタグを持ち、「これはCanonical Relationではない」という注記を含む。この結果を保存モデル(RowRelationDocument)へ書き戻す経路は実装していない。

```
Canonical Relation群(referral, contact 等の客観的事実。canonical_basisで正当化済み)
     ↓ Analysis(co_occurrence_analysis) ※実験的・参考実装
「AとBの間に、これだけの客観的Relationが存在する」という分析結果
     ↓ (人間の判断)
「friendらしい」という解釈 ※ここはシステムが断定しない
```

## 対称性について

friend等の主観的分類は、対称なRelationとして扱わない。AがBをfriendと認識していても、B→Aを自動生成することはない。

- `RowRelation`はCSVの1行から生成され、行に存在しない関係を追加で生成する経路はコード上どこにも存在しない(`csv_to_row_relations`は入力行数と生成Relation数が常に一致する)。
- source_labelの値がfriendであっても、逆方向のRelation(B→A)が自動生成されないことをテストで確認している(`tests/test_canonical_policy.py`の`test_a_to_b_friend_label_does_not_create_b_to_a`)。
- 相互性(両方向とも記録されていること)が必要な場合は、入力データ自身が両方向を別々の行として記録するか、Projection(Analysis)側で「A→BとB→Aの両方が記録されているか」を確認する形で表現する。保存モデル側が推測で補うことはない。

## 将来概念が変化しても保存モデルが壊れない理由

- Canonical Relationのvocabulary(`relation_kind`: referral, contact等)は、社会的合意ではなく観測可能な行為を指すため、比較的安定している。「紹介する」という行為の定義は、10年後も大きくは変わらない。
- `attribute`への昇格は、そのつど`canonical_basis`という明示的な根拠を伴うため、「何が客観的とされていたか」の履歴が常に残る。将来、ある分類の妥当性が見直されても、根拠が明文化されているため再検討しやすい。
- 一方、source_labelに入る語彙(friend, trusted, VIP, active, segment-A等)は変化する可能性が高いが、これらはそもそも**スキーマに組み込まれていない**。source_labelは任意の文字列を受け入れる自由記述であり、語彙が増減しても、モデル自体(`RelationField.kind == "source_label"`という構造)は何も変更を必要としない。
- banned list(`NON_CANONICAL_LABEL_TERMS`)自体も、lint専用であり、モデルの構造とは独立している。将来語彙が増減しても、リストを更新するだけで済み、既存の保存データの意味やスキーマは変わらない。何よりも、**banned listが空であっても、または誤っていても、Canonical化のデフォルトはsource_labelのままであるため、モデルの安全性はリストの正しさに依存しない**(docs/99決定23)。
- 逆に、もしfriend等をCanonical Relationの型として直接スキーマに組み込んでいた場合、社会的概念が変化するたびにスキーマ移行が必要になっていたはずである。この設計はそれを避けている。

## セルフレビュー: Canonical RelationとInterpretation/Analysis/Projectionは完全に分離できているか

### 分離できている点
- Canonical性の判定が、`canonical_basis`(relation_kindレベル)と`attribute_columns`への明示的昇格(フィールドレベル)という、2段階の積極的な宣言に基づいており、値の内容によって暗黙に決まることがない(`test_unlisted_column_defaults_to_source_label_regardless_of_its_value`)。
- banned listはlint専用であり、その結果(該当なし)が客観性の証明として扱われないことをテストで明示している(`test_lint_does_not_prove_correctness`)。
- `RelationField.kind`が`role`/`attribute`/`source_label`を明確に区別し、JSON上でも区別が可視化される(`source_labels`は`attributes`と別のキーで出力される、`edge_list_projection`・`hub_centered_projection`)。
- `relation_kind`(referral, contact)がbanned listに一致しないことを、両fixtureで機械的に検証している(`test_no_fixture_stores_a_subjective_relation_kind`)。
- Mermaid・edge listのラベルには`relation_kind`のみが使われ、source_labelの値が可視化のラベルとして描画されることはない(`test_full_contact_network_mermaid_never_shows_banned_terms`で回帰確認)。
- `co_occurrence_analysis`はsource_labelの値を一切読まず、結果に`"kind": "analysis"`という明示的なタグを付け、保存モデルへの書き戻し経路を持たない。これは実験的・参考実装であり、名簿PoCの中心機能ではないことを本ドキュメント・README双方で明記した。
- 対称性の自動生成がないことをテストで確認済み。

### 残課題
1. **境界的な値の扱いが未確定(docs/99決定22, docs/16)。** `referral_type`(professional/personal/business)のような値を、`attribute_columns`へ昇格させてよいかどうかの一般原則がない。現状は個別の`canonical_basis`の説得力に依存しており、その説得力自体を検証する仕組みはない。
2. **`canonical_basis`の内容そのものは検証されない。** 空文字列でないことだけを機械的にチェックしており、記述された根拠が実際に説得力を持つかどうかの判定は、常に人間に委ねられている(これは意図的な設計であり、真に自動化すべきものではないと考えるが、運用上の徹底が必要)。
3. **`attribute_columns`への昇格は、relation_kind単位でしか行えない(列ごとの個別根拠は持たない)。** 現状は1回のingestで1つの`canonical_basis`しか持てず、複数の属性列それぞれに異なる粒度の根拠を与えることはできない。
4. **`source_label`をgroup_by対象にできる設計(`context_grouped_projection`)は、便利さと引き換えに、"friendでグルーピングする"という行為自体がCanonical未昇格の分類を軸にした分析であるという自覚を、呼び出し側に要求する。** 出力に`matched_field_kind`を含めて区別可能にはしたが、呼び出し側がその意味を無視して扱うことは防げない。
5. **`co_occurrence_analysis`はまだ非常に単純(2者間の客観的Relationの単純カウント)である。** docs/19が例示する「同じコミュニティ」「興味の近さ」等の信号を組み合わせた、より豊かな分析は未実装(docs/16)。これは実験的機能であるため優先度は高くない。
6. **source_label同士の意味的な重複や矛盾(例: 同じペアに"friend"と"colleague"が同時に記録されている)をどう扱うかは未検討。** Canonical化しない前提であれば、単に両方保存すればよいだけだが、Analysisで組み合わせる際の扱いは今後の課題。

これらはいずれも、Canonical Relationの保存モデル自体を揺るがす問題ではなく、Analysis/Projection側の高度化・運用の徹底に関する課題として、docs/16に記録する。
