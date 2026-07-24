# YAMLによる複数の仮記法

## 位置づけ
本ドキュメントのYAMLは、正式なSchemaでも実装仕様でもない。Relation-Projectionの発想を、抽象的な議論だけで終わらせず具体的に検証するための、仮の記法(議論用スケッチ)である。プログラミング言語・データベース・正式なYAML/JSON Schemaは、本フェーズでは確定しない(docs/08)。

## 案A: Subject-Predicate-Object形式(RDFに近い二項関係)

```yaml
relations:
  - subject:
      unresolved_ref: row-001
    predicate: named_as
    object:
      value: 山田太郎
    context:
      source: members.csv
      row: 2
      column: name

  - subject:
      unresolved_ref: row-001
    predicate: identified_as
    object:
      scheme: employee-number
      value: A-001
    context:
      source: members.csv
      row: 2
      column: employee_id

  - subject:
      unresolved_ref: row-001
    predicate: member_of
    object:
      value: 営業部
    context:
      source: members.csv
      row: 2
      column: department

resolution:
  candidates:
    - projection_ref: person-view-001
      based_on:
        - relation-001
        - relation-002
        - relation-003
      confidence: tentative

projection:
  target: csv
  columns:
    - header: 氏名
      select:
        relation: named_as
    - header: 社員番号
      select:
        relation: identified_as
        where:
          scheme: employee-number
    - header: 所属
      select:
        relation: member_of
  ordering:
    preserve_source_rows: true
  reversibility:
    required:
      - values
      - row_order
      - column_order
      - blanks
      - duplicates
```

### 案Aへの検討(この形式をそのまま採用しない)
- **subject / predicate / object形式が、今回の発想に適しているか**: RDFのトリプルに強く寄せた形式であり、docs/04で述べた「既存理論への安易な還元をしない」という方針と緊張関係にある。
- **predicateという語が関係を単純化しすぎないか**: `named_as`, `member_of` のように、predicateを固定語彙のラベルとして扱うと、関係が持ちうる複数の側面(いつ、誰が、どんな文脈で)がcontextフィールドへ追いやられ、関係の"主要な構造"と"付随情報"が非対称に扱われてしまう。
- **Relation自体に参加者・役割・時点・文脈を持たせるべきか**: 案Aではcontextが関係の外側に付随する形になっているが、docs/11(時間)の要求を踏まえると、時点も関係の"中心的な構成要素"として扱うべきという考え方もありうる(案B)。
- **二項関係だけで足りるか**: 「異動」のように、対象・旧所属・新所属・発効日が同時に関わる事実は、二項関係の組み合わせ(`member_of` の終了+新しい `member_of` の開始)で表現することもできるが、それでは「1つの異動という出来事」としてのまとまりが失われる(案B)。
- **subjectの存在を前提にすることで、結局Entity中心へ戻っていないか**: `unresolved_ref` という形でEntityの確定を先送りしてはいるが、「何かを参照する」という構造自体は保持しており、完全にEntity中心を排除できているわけではない。これはdocs/05の案2(Relation先行)の実務的な妥協点と同じ性質の緊張である。
- **unresolved_refは何を参照しているのか**: 現時点では「まだ同一性が確定していない、Source Record由来の一時的なまとまり(ここでは行)」を指す、便宜的な内部参照(docs/05表: 記録内部でRelationを参照する技術的ID)として位置づける。
- **行そのものを一時的なまとまりとして扱ってよいか**: 実務上は妥当だが、「1つの行=1つの対象」という前提を最初から持ち込むことになり、1つのセルに複数の値がある場合や、複数行が同一対象を指す場合(docs/14の拡張ケース)には対応できない。あくまで最小PoCでの簡略化と位置づける。

## 案B: 役割付きn項関係形式

```yaml
relations:
  - id: rel-0007
    kind: named_as
    participants:
      subject: { unresolved_ref: row-002 }
      value: { literal: "山田太郎" }
    time:
      recorded: 2026-04-01
    context:
      source: members.csv
      row: 2
      column: name

  - id: rel-0031
    kind: transferred
    participants:
      subject: { unresolved_ref: row-002 }
      from_department: { literal: "開発部" }
      to_department: { literal: "営業部" }
    time:
      valid_from: 2026-04-01
    context:
      source: members.csv
      row: 2
      column: 備考
      interpretation:
        evidence: "備考欄の「前任: 開発部」という記述から推定"
        author: rule:transfer-note-parser
        confidence: tentative
```

検討: `participants` をオープンな連想配列にすることで、二項に限定されない参加者を表現できる。時間・文脈を関係の中心的な構成要素として明示的に持たせやすい。一方、`kind` ごとに `participants` の形が変わるため、汎用的な処理(すべての関係を一様に走査する等)がしにくくなる。

## 案C: 出来事(Observation/Interpretation)中心形式

```yaml
observations:
  - id: obs-0007
    source:
      file: members.csv
      row: 2
      column: 所属
    raw_value: "営業部"

interpretations:
  - id: int-0007
    based_on: obs-0007
    reads_as:
      kind: member_of
      subject: { unresolved_ref: row-002 }
      object: { literal: "営業部" }
    author: rule:column-department
    time: 2026-04-01
    confidence: high
    alternatives: []
```

未知のRelation(docs/12)の表現例:

```yaml
observations:
  - id: obs-0099
    source:
      file: members.csv
      row: 2
      column: 備考
    raw_value: "前任者から引継ぎ"

interpretations: []

relation:
  type: unresolved
  based_on: obs-0099
  interpretation:
    status: unresolved
```

検討: docs/12のSource Record/Observation/Interpretation/Relationの区別を、YAMLの構造そのものに反映した形式。解釈の根拠・確信度・代替解釈を自然に持たせられる。一方、記述量が多くなり、単純な関係(名前程度)でも冗長になりやすい。

## 比較(収束させない)
| 観点 | 案A(S-P-O) | 案B(役割付きn項) | 案C(Observation中心) |
|---|---|---|---|
| 記述の簡潔さ | 高い | 中 | 低い(冗長) |
| n項関係・時間の表現力 | 低い | 高い | 中(interpretationsで補える) |
| docs/02・docs/12のパイプラインとの対応の明確さ | 低い | 中 | 高い |
| 既存理論(RDF)への近さ(=避けたい還元のリスク) | 高い | 中 | 低い |

## 名簿PoCでの暫定採用
名簿PoCでは、**案Cをベースに、Relation本体の記述には案Bのparticipants形式を採用する**(docs/99決定10)。理由: docs/12で必須とした Source Record / Observation / Interpretation の区別をYAML上でも保つことを優先し、かつ異動のような多項関係(docs/14の拡張ケースへ将来つながる)にも耐えられる形にするため。ただし、これは正式なSchemaとしては確定しない。
