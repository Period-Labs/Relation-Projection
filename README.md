# Relation Projection

## 1. このプロジェクトは何か
「対象(モノ)よりも関係(Relation)の方が根源的なのではないか」という仮説を出発点に、あらゆる表現をRelationとして捉え直し、それらの間の変換をProjection(射影)として説明するための、表現に依存しない設計思想を研究するプロジェクトです。

これはデータ変換ツールの仕様書ではありません。特定のフォーマット(CSV、RDF、Property Graph等)の実装や再発明を目指すものでもありません。「関係性が対象に先立つのではないか」という問いを、検証可能な形で掘り下げる研究プロジェクトです。

## 2. 発想の起点
本プロジェクトは、名簿やデータ変換といった実務課題から始まったのではない。次の問いから始まっている。

### 「対象」よりも「関係性」が先なのではないか
私たちは通常、「モノ(Entity)がまず存在し、その後にモノ同士の関係(Relation)が生まれる」と考える。しかし、この順序は本当に正しいのか。むしろ、関係の記録が積み重なることで、事後的に「モノ」らしきまとまりが立ち現れているだけではないか、という疑いが本プロジェクトの出発点である。

### 「私」とは関係性の束ではないか
この問いを個人にまで適用すると、「私」という個体も、独立した実体としてではなく、ある名前で呼ばれている・ある組織に所属している・誰かの親である・あるメールアドレスを使用している、といった関係性の束、あるいは関係性そのものとして記述できるのではないか、という仮説に至る。

### 名前やIDも属性ではなくRelationではないか
同様に、名前やIDのような、対象を指し示す固定的なキーとして扱われがちなものも、実は対象に内在する本質的な属性ではなく、「ある文脈・ある識別体系において、この表記/値で呼ばれている」というRelationとして記述できるのではないか。

これらの問いが先にあり、それを検証可能な形にするための最初の具体的な実験として、後述のExcel/CSV名簿PoCを選んだ、という順序である。**名簿PoCは、この問いを検証するための最初の実験であり、プロジェクトの目的そのものではない。**

## 3. 中心仮説
上記の問いを、反証可能な形に整理したものが次の4つの仮説である。いずれも賛成ありきの前提ではなく、反証可能な仮説として扱う(docs/08, docs/15)。

- **H1**: あらゆる表現は、共通の抽象的な構造(Relation)を、観点に応じて具体化(Projection)した結果として説明できる。
- **H2**: 「私」のような個人も、関係から独立して存在する固定的なEntityではなく、関係性の束、あるいは関係性そのものとして記述できるのではないか。
- **H3**: 名前は、Entity固有の本質的属性ではなく、「ある文脈において、ある表記によって呼ばれている」というRelationとして記述できる可能性がある。
- **H4**: IDもまた対象そのものではなく、「ある識別体系において、この値で識別される」というRelationとして扱える可能性がある。

## 4. なぜProjectionという考え方になるのか
H1〜H4を採用すると、次の帰結が生まれる。Relationそのものは直接観測できない(docs/04)。私たちが実際に目にするExcel名簿、テーブル、JSON、画面などは、すべてRelationが何らかの観点で具体化された結果に過ぎない。この「Relationから具体的な表現を生成する操作」を、本プロジェクトでは **Projection(射影)** と呼ぶ。

したがって、Projectionは単なるフォーマット変換の言い換えではなく、「関係性が根源的である」という中心仮説から論理的に要請される概念である。表現同士を直接比較するのではなく、常に「どのRelationの、どの観点からのProjectionか」という形で説明することが、本プロジェクトの基本操作になる(docs/03)。

## 5. 最初の検証対象
上記の仮説は、抽象的な思考実験のままでは検証できない。そこで、最初の具体的なPoC(概念実証)として、Excel/CSVの名簿を選んだ。

### Excel/CSV名簿
一般的な名簿は、1行が1人、氏名・メールアドレス・所属・役職などが列、氏名やIDがその人を示すキーとして扱われる、という形で運用されている。

### なぜ名簿なのか
名簿は、「1行が1人」「氏名やIDがキーとして扱われる」という、まさにH2〜H4が疑問視する前提(対象が先にあり、名前やIDはその固定的な属性である、という前提)が最も素朴な形で現れる、身近な例だからである。この前提を一度素直に受け入れた上で、それをRelationとして分解し、再び名簿へ組み立て直すことで、仮説がどこまで成り立つかを確認できる。

### 何を検証するのか
> Excel/CSVの名簿をRelationによる中間表現へ変換し、そこから再びExcel/CSVを組み立て直したとき、情報や意味を変容させず往復できるか?

単なるCSVのシリアライズ形式変換ではない。値だけでなく、型・行順・列順・空欄・NULL相当値・重複・表記揺れ・同姓同名・列名・列構造・元のセル位置・文脈・意味・識別の根拠までを検証対象とする(docs/01, docs/07, docs/14)。

**この名簿PoCはプロジェクトの目的そのものではなく、中心仮説(H1〜H4)を反証可能な形で検証するための、最初の実験に過ぎない。** PoCが成功しても仮説が証明されたことにはならず、PoCで反例が見つかれば仮説の射程を見直す(docs/08, docs/15, docs/16)。将来的には、名簿以外の表現(文書、画面、イベントログ、組織図等)でも同様の検証を行うことを想定している。

## 6. 前提として置かないこと
- **Relationを、`Entity -- Relation --> Entity` という一般的なグラフ形式として最初から定義しない。** この形式は、関係づけられるモノがすでに個別化されていることを前提にする。本プロジェクトは、Relationの記録から、後からEntityらしきまとまりが現れる可能性を検討する(docs/04, docs/05)。
- **Entity(実体)を、最初から自明な「モノ」として置かない。** 名前やIDのような、人が実体のキーとして扱いがちなものも、固定的なEntityの証というより、ある関係の中で成立する表現ではないか、という仮説から出発する(docs/05)。
- **RDF、Property Graph、ERモデル、Relational Model、Knowledge Graph、Event Sourcing、EAV、Hypergraph、Category Theory、Relational Ontology、Process Philosophyなど既存の理論へ、この発想を安易に押し込めない。** 比較は行うが、還元はしない(docs/04)。
- **「あらゆる表現はRelationのProjectionとして説明できる」という考えを、反証可能な仮説として扱う。** 実務的なストレステストはdocs/08、存在論的・論理的な問い(無限後退の問題を含む)はdocs/15に記録する。
- **friend・trusted・VIPのような社会的・心理的分類を、客観的な事実であるかのようにCanonical Relationとして保存しない。** 「異なる観測者が同じ根拠から同じRelationを記録できるか」を保存の基準とする(docs/19)。

## 7. 射程(どこまで考えるか)
本プロジェクトが検証しようとしている仮説(H1〜H4)は、名簿という卑近な実務課題から、個人の同一性(「私とは何か」)という哲学的な問いまで、単一の枠組みで貫通しうる射程を持つ(docs/05)。この射程の広さそのものが、Relation/Projectionという捉え方を検討する価値を示していると考えるが、これは結論ではなく、今後の検証を通じて確認していく仮説の一部である。将来的には、名簿だけでなく、文書・画面・イベントログ・組織図など、より幅広い表現形式への適用も検討範囲に含まれる(docs/16)。

## 8. 現在のフェーズ
設計フェーズのみ。実装・API・クラス構成・正式なJSON Schema・正式なYAML Schema・プログラミング言語・データベース・永続化方式・具体的なディレクトリ構成の細部は扱わない(docs/08)。本プロジェクトは、PDM・Orchestrate・Concert Masterのいずれの派生でも一部でもない。それらとは独立した、ゼロベースの発想として設計する。

## 9. ドキュメント一覧
1. [中心仮説と最初の検証対象](docs/01-problem.md)
2. [基本概念(パイプライン)](docs/02-concepts.md)
3. [Projectionとは何か](docs/03-projection.md)
4. [Relationとは何か](docs/04-relation.md)
5. [Entityとの違い(5つの案)](docs/05-entity-vs-relation.md)
6. [Projectionの条件](docs/06-projection-conditions.md)
7. [可逆性について(8つのレベル)](docs/07-reversibility.md)
8. [制約・前提](docs/08-constraints.md)
9. [用語集](docs/09-glossary.md)
10. [今後必要になりそうなモデル](docs/10-future-models.md)
11. [時間モデルの論点](docs/11-time.md)
12. [Source Record・Interpretation・未知のRelationの扱い](docs/12-interpretation-and-unknowns.md)
13. [YAMLによる複数の仮記法](docs/13-notation-sketches.md)
14. [Excel/CSV名簿PoCの設計](docs/14-roster-poc.md)
15. [反証ケース(存在論的・論理的な問い)](docs/15-falsification-cases.md)
16. [未決事項と次に検証すべき実験](docs/16-open-questions.md)
17. [PoC実装ノート(名簿CSV往復)](docs/17-poc-implementation.md)
18. [Relationのネットワーク的なProjection(紹介・接触の実装検証)](docs/18-relation-network-projection.md)
19. [Canonical Relation設計原則(Grand Rule)](docs/19-canonical-relation-design-principles.md)
20. [3ロール以上のRelation(n項Relation)の設計検討](docs/20-n-ary-relation-design.md)
21. [人間関係を起点にしたRelation設計の再検討](docs/21-human-relation-first-design.md)
22. [「出来事の保存」から「Relationの保存」への再検討](docs/22-relation-over-event-reconsideration.md)
23. [設計判断ログ(複数案比較)](docs/99-decision-log.md)

## 10. 最初のPoC実装(実行例)
Excel/CSV名簿の往復変換(CSV → Relation表現 → CSV)を検証する、最小のPoC実装が `relproj/` にあります(Python標準ライブラリのみ、追加インストール不要)。**このPoCは、5節で述べた「最初の検証対象」の実装であり、プロジェクトの目的そのものではありません。** 詳細はdocs/17を参照してください。

```bash
# CSV -> Relation表現(JSON)
python3 -m relproj ingest tests/fixtures/01_simple.csv -o /tmp/relations.json

# Relation表現(JSON) -> CSV
python3 -m relproj project /tmp/relations.json -o /tmp/regenerated.csv

# 往復変換を一括実行し、比較レポート(可逆性レベルごとの判定)も出力
python3 -m relproj roundtrip tests/fixtures/01_simple.csv -o /tmp/regenerated.csv --report /tmp/report.json

# テスト実行
python3 -m unittest discover -s tests -t . -v
```

このPoCは名簿(属性表)に限定されません。人物を含まない表(在庫・イベント・設備点検・キー値設定)でも同じパイプラインが無改造で動くこと、および名簿を「人物属性の並び」ではなく「人物・組織間のRelationのProjection」として扱えることを、後方互換の拡張(`ingest-network`/`project-network`)で検証しています。詳細はdocs/18を参照してください。

また、friend・trusted等(その他、activeやsegment-Aのような一見中立的な分類も含む)は、明示的な根拠(`--canonical-basis`、`--attribute`)なしにCanonical Relationとしては昇格させず、既定では「入力元がそう分類していた」という事実(source_label)としてのみ保持します(docs/19)。この分類にもとづく分析(`analyze-pair` / `co_occurrence_analysis`)は**実験的・参考実装**であり、Canonical modelとは独立しています。名簿PoCの中心的な検証対象はあくまでCSV↔Relationの往復可逆性(docs/07, docs/14)であり、この分析機能ではありません。
