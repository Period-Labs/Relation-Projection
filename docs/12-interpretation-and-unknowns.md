# Source Record・Interpretation・未知のRelationの扱い

## Source RecordとInterpretationを分離する理由
名簿のセル値「営業部」は原本(Source Record)に存在する事実である。しかし、それを「この人は営業部に所属している」と読むことは、システムまたは人間による解釈(Interpretation)である。この2つを混同すると、次の問題が起きる。

- 解釈が誤っていた場合、元の記録まで書き換えてしまい、訂正の余地がなくなる。
- 「なぜこの関係が成立するとされたのか」という根拠を、後から追跡できなくなる。

そこで本プロジェクトは、少なくとも次の6つを区別する(docs/02のパイプラインの詳細)。

- Source Record
- Observation
- Interpretation
- Relation
- Resolution
- Projection

## 6段階の具体例(1人分のウォークスルー)
members.csv の2行目(氏名: 山田太郎、メール: taro@example.com、所属: 営業部、社員番号: A-001)を例にする。

1. **Source Record**: 2行目のセルの並びそのもの。改変・解釈を加える前の原本。
2. **Observation**: 「2行目、列"氏名"の値は"山田太郎"」「2行目、列"所属"の値は"営業部"」のように、セル単位で切り出した事実。まだ「これが人名だ」「これが所属を表す」という意味づけはしていない(列名から機械的に対応づけただけ、という整理も可能)。
3. **Interpretation**: 「2行目の対象は"山田太郎"という表記で呼ばれている」「2行目の対象は営業部に所属している」という意味づけ。この段階で初めて「これは人物についての情報だ」という前提が入る。
4. **Relation**: `named_as(row-002, "山田太郎")`、`member_of(row-002, "営業部")` のような、構造化された関係の記述として定式化される。
5. **Resolution**: `named_as`、`identified_as(社員番号 A-001)`、`used_email(taro@example.com)` などの複数のRelationが、同一の対象(row-002)へ収束していると推定される。この推定自体が「暫定的」であり、後に同姓同名や誤記が発覚すれば覆りうる。
6. **Projection**: Resolutionされた対象の集合から、「連絡先一覧」という観点でCSVを生成する。

## 未知のRelationの扱い
すべてのObservationが、既知の意味に解釈できるとは限らない。たとえば「備考」列に「前任者から引継ぎ」と書かれていた場合、これが何を意味する関係なのか、既存の型(`named_as`, `member_of` 等)には当てはまらない。このような場合、無理に既存の型へ押し込めるのではなく、「型が未確定である」こと自体を記録する。

## 保持すべき情報(解釈前後を通じて)
- **raw record**: 元のSource Record(改変しない)
- **interpreted relation**: 導かれたRelation(あれば)
- **interpretation evidence**: なぜそう解釈したかの根拠
- **interpretation author**: 誰が(人か、どのルール/処理か)解釈したか
- **interpretation time**: いつ解釈したか(docs/11の解釈時間)
- **confidence**: その解釈がどの程度確からしいか
- **alternative interpretations**: 他にありえる解釈の候補

これらはJSON SchemaやYAML Schemaとして確定するものではなく(本フェーズのスコープ外)、「何を記録しておくべきか」という概念的な要件として整理する。docs/13にYAMLでの仮の書き方の例を示す。

## 解釈は上書きしない
新しい解釈が得られても、古い解釈やSource Recordを削除・上書きしない。解釈の履歴として積み重ねる(docs/11の時間モデル、docs/10の「表現の進化モデル」と関係する)。これにより、「なぜ以前は違う解釈をしていたのか」を後から追跡できる。

## 未知のRelationと仮説H1の関係
未知のRelation(型が未確定なもの)の存在は、仮説H1(あらゆる表現はRelationのProjectionである)への反証ではない。むしろ、「Source Recordとして記録されている限り、それは少なくとも"何らかの型を持つRelationの候補である"という形で説明可能である」という、H1のより緩やかな主張を支えるものとして位置づける。ただし、型が永久に未確定のまま残るケースが実務上どの程度発生するかは、docs/14のPoCおよびdocs/16のストレステストで確認する。
