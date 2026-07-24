# Relation Projection

## これは何か
あらゆる表現(Excel/CSVの名簿、データベースのテーブル、JSON、画面、文書など)を **Relation(関係)** として捉え直し、それらの間の変換を **Projection(射影)** として説明するための、表現に依存しない設計思想を整理するプロジェクトです。

現在のフェーズは設計フェーズのみです。実装・API・クラス設計・JSON Schema・データベース・永続化方式・ディレクトリ構成の細部は扱いません。

本プロジェクトは、PDM・Orchestrate・Concert Masterのいずれの派生でも一部でもありません。それらとは独立した、ゼロベースの発想として設計します。

## 発想の起点(検証したいこと)
最も具体的な出発点は、次の思考実験です。

> Excel/CSVの名簿(1行1人、氏名・メールアドレス・所属・役職などが列)を Relation による中間表現へ変換し、そこから再び Excel/CSV を組み立て直したとき、情報や意味を変容させず往復できるか?

これは単なるCSVのシリアライズ形式変換ではありません。値だけでなく、型・行順・列順・空欄・NULL相当値・重複・表記揺れ・同姓同名・列名・列構造・元のセル位置・文脈・意味・識別の根拠までを検証対象とします(docs/01, docs/07, docs/14)。

## 中心仮説
- **H1**: あらゆる表現は、共通の抽象的な構造(Relation)を、観点に応じて具体化(Projection)した結果として説明できる。
- **H2**: 「私」のような個人も、関係から独立して存在する固定的なEntityではなく、関係性の束、あるいは関係性そのものとして記述できるのではないか。
- **H3**: 名前は、Entity固有の本質的属性ではなく、「ある文脈において、ある表記によって呼ばれている」というRelationとして記述できる可能性がある。
- **H4**: IDもまた対象そのものではなく、「ある識別体系において、この値で識別される」というRelationとして扱える可能性がある。

いずれも賛成ありきの前提ではなく、反証可能な仮説として扱います(docs/08, docs/15)。

## 前提として置かない/慎重に扱うこと
- **Relationを、`Entity -- Relation --> Entity` という一般的なグラフ形式として最初から定義しません。** この形式は、関係づけられるモノがすでに個別化されていることを前提にします。本プロジェクトは、Relationの記録から、後からEntityらしきまとまりが現れる可能性を検討します(docs/04, docs/05)。
- **Entity(実体)を、最初から自明な「モノ」として置きません。** 名前やIDのような、人が実体のキーとして扱いがちなものも、固定的なEntityの証というより、ある関係の中で成立する表現ではないか、という仮説から出発します(docs/05)。
- **RDF、Property Graph、ERモデル、Relational Model、Knowledge Graph、Event Sourcing、EAV、Hypergraph、Category Theory、Relational Ontology、Process Philosophyなど既存の理論へ、この発想を安易に押し込めません。** 比較は行いますが、還元はしません(docs/04)。
- **「あらゆる表現はRelationのProjectionとして説明できる」という考えを、反証可能な仮説として扱います。** 実務的なストレステストはdocs/08、存在論的・論理的な問い(無限後退の問題を含む)はdocs/15に記録します。

## 射程(どこまで考えるか)
このモデルを突き詰めると、「私とは何か」という問いにも接続します。本プロジェクトはこれを結論として主張するのではなく、Relation/Projectionという枠組みがどこまでの射程を持ちうるかを確認するための思考実験として扱います(docs/05)。

## 読む順番
1. [問題設定と中心仮説](docs/01-problem.md)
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
17. [設計判断ログ(複数案比較)](docs/99-decision-log.md)

## スコープ外(現時点)
- 実装、API、クラス構成、正式なJSON Schema、正式なYAML Schemaなどの技術的表現
- プログラミング言語、データベース、永続化方式の選定
- 具体的なディレクトリ構成の細部
- PDM・Orchestrate・Concert Masterの用語・構造の継承
