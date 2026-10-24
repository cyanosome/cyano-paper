# 情報工学分野における学術論文の自律協調執筆に向けたLLMマルチエージェント・MCP統合アーキテクチャ設計書

## 1. エグゼクティブサマリー：自律協調執筆システム構築における最重要設計判断 Top 3

コンピュータサイエンス（CS）分野、とりわけ情報処理学会（IPSJ）および電子情報通信学会（IEICE）の査読付き論文や研究会技術報告（4〜8ページ規模）を対象とした自律協調執筆システムの構築においては、汎用的なテキスト生成パイプラインとは本質的に異なるアーキテクチャ上の意思決定が求められる 1 。既存の自律研究・執筆フレームワークの失敗事例と最新のベンチマーク評価を統合分析した結果、システムの成否を分ける最重要設計判断は以下の3点に集約される

### 設計判断1：パラメトリック知識と外部証拠の絶対的分離による「決定論的引用束縛（Deterministic Citation Grounding）」の確立

大規模言語モデル（LLM）の内部パラメトリック知識に依存した文献引用や先行研究の記述は、学術論文執筆において致命的な欠陥をもたらす。先行研究の実験データによれば、検索拡張生成（RAG）を伴わない単体LLMの引用ハルシネーション率（非実在文献の捏造または出典と主張の不一致）は、GPT-4で39.2%、GPT-3.5で47.5%、Claude-2で60.3%に達し、さらに複数論文の統合タスク（ScholarQABench）におけるGPT-4oの引用ハルシネーション率は78〜90%に及ぶ。また、自律研究システムであるThe AI Scientist-v2においても、生成されたLaTeX原稿内で文献参照が未解決（[?]）となる問題や引用の不正確さが依然として報告されている。

したがって、本システムでは「LLMによるBibTeXエントリの直接生成」および「全文テキストからの自由要約による引用」をシステムレベルで完全禁止する。代わりに、Model Context Protocol（MCP）を介してローカルZoteroデータベース（zotero-mcp）やSemantic Scholar APIと連携し、LIBRARIANアーキテクチャが採用する「書き換えなし文識別子抽出（Verbatim Sentence ID Extraction）」を導入する。執筆エージェントは、事前検証された書誌データベースに存在するcitation_keyと、そこから抽出された原文パッセージの識別子（evidence_id）のペアのみを参照でき、PandocおよびLaTeXコンパイル前の静的検査で1対1対応が破綻したドラフトは即座に棄却される設計とする。

### 設計判断2：コンテキスト局所化（Context Isolation）と「主張・証拠トレースグラフ」による章間論理乖離の防

IPSJやIEICEの4〜8ページの論文（日本語で約12,000〜24,000文字、トークン換算で約10k〜20kトークン）の執筆において、原稿全文と収集文献チャンク、実験データログをすべてのエージェントのコンテキストウィンドウに常時投入する設計は、APIクォータの枯渇を招くだけでなく、中間コンテキストへの注意機構の分散による指示追従性の低下と章間の論理的乖離を引き起こす。特に、第1章（はじめに）で宣言した「本研究の主貢献（Contributions）」が、第5章（実験評価・考察）の数値結果によって裏付けられず、第6章（むすび）で別個の結論へと変質する事象が多発する。
これを解決するため、システム全体で単一の「不変コアアンカー（Immutable Core Anchor：論文タイトル、アブストラクト、第1章の貢献リストJSON、グローバル数式記号表）」を定義し、各章の執筆エージェント（Section Drafter）には「不変コアアンカー」「対象セクションのアウトラインと直接の証拠データ」「直前セクションの300トークン要約」のみを動的に注入するコンテキスト局所化アーキテクチャを採用する。さらに、第1章の各貢献項目（C1, C2, ...）と第3章の提案手法の式・アルゴリズム、第5章の実験テーブル・図表を双方向ポインタで結ぶ「主張・証拠トレースグラフ」を上位のOrchestratorが管理し、構造的整合性を機械的に担保する。

### 設計判断3：決定論的静的解析（textlint / LaTeX MCP）と弱点箇条書きレベル合議制査読のハイブリッド収束制御

日本語学術文体（「である調」の徹底、主観的推測表現の排除、サ変名詞の冗長表現の抑制）の維持をLLMの自己省察（Self-Reflection）プロンプトのみに委ねた場合、トークンを浪費するばかりか修正のたびに別の箇所で文体違反が再発する。また、執筆エージェントと査読エージェントの間で無制約なフィードバックループを回すと、表現の微修正を繰り返す修正無限ループ（Oscillation）に陥る。

本設計では、文体・表記・構文の検証をLLMから切り離し、自然言語リンターであるtextlintのMCPサーバーおよびmcp-pandocによる決定論的検証レイヤーへオフロードする。具体的には、textlint-rule-preset-ja-technical-writing、ja-no-weak-phrase（「〜かもしれない」「思われる」等の禁止）、ja-no-redundant-expression（「〜を行う」「〜することが可能」等の排除）、no-mix-dearu-desumasu（常体統一）をMCPツールとして実行し、冪等性のある静的解析でエラーをゼロに収束させる。その上で、LLM査読エージェント（Peer Reviewer）は、IPSJおよびIEICEの4大査読基準（新規性・有効性・信頼性・了解性）と論理突合のみに専念させ、DIAGPaperおよびAgentReviewの知見に基づく「弱点箇条書き単位の重要度（Severity）スコアリング」と「最大反復回数（Max Iterations = 3）＋Area Chair（AC）エージェントによる強制裁定」を組み合わせることで、有限ステップでの高品質な収束を保証する

## 2.最先端自律研究・学術執筆フレームワークの構造分析と比較

自律的な科学発見および長文学術テキスト生成の領域では、単一プロンプトによる生成から、外部ツールと専門役割を持つ複数エージェントの協調アーキテクチャへとパラダイムシフトが進行している。

### 2.1 エージェントトポロジーの3類型と特性比較

既存の学術執筆・自律研究システムにおけるマルチエージェントのトポロジーは、「直列パイプライン・自己省察型」「階層型オーケストレータ・木探索型」「多視点対話・ピアレビュー合議型」の3類型に分類される。

第一の類型である直列パイプライン・自己省察型（Sequential Pipeline with Self-Reflection）には、Sakana AIのThe AI Scientist（v1 / v2）の執筆モジュールやAutoSurveyの基本骨格が該当する。この方式は、アイデア創出、実験実行、アウトライン生成、ドラフト執筆、リフレクション（自己省察・修正）を直列のステージとして実行するため実装が明快であり、ステージ間の入出力スキーマを固定しやすいという利点を持つ。しかしその反面、後段の執筆・査読ステージで発覚した論理的欠陥（例えばベースライン比較実験の不足や先行研究との差別化軸の誤り）を上流のサーベイや実験ステージへ差し戻す動的なバックトラックが困難であるという構造的限界を抱えている。

第二の類型である階層型オーケストレータ・木探索型（Hierarchical Orchestrator / Agentic Tree Search）は、The AI Scientist-v2の実験管理モジュール（Experiment Manager）やAutoSurvey2、そしてPaperMentorが採用するトポロジーである。上位のオーケストレータ（またはディスパッチャ）が論文の構造要素や研究課題を有向非巡回グラフ（DAG）や木構造として分解し、下位のワーカーエージェント（セクション別ドラフターや12種の専門レビューエージェント）へ並列にタスクを割り当て、結果を統合・重複排除する。この構造はコンテキスト局所化との親和性が極めて高く、4〜8ページの論文の各章を独立したコンテキストで高密度に生成・検証できる一方で、並列生成された章間の用語や文体の不統一（Stylistic Inconsistencies）を解消するための後段統合モジュールが必須となる。

第三の類型である多視点対話・ピアレビュー合議型（Multi-Perspective Discourse & Peer Review Consensus）は、Stanford大学のSTORMおよびCo-STORM（Pre-writing段階のエキスパート対話）ならびにAgentReviewおよびDIAGPaper（査読段階の合議制）が採用するトポロジーである。Co-STORMでは「モデレーター（Moderator）」と複数の「ドメインエキスパート（Experts）」がターン管理プロトコル（DiscourseManager）の下で対話し、リトリーバが検索したものの過去のターンで未使用だった情報に触発された質問を生成することで、人間や単一エージェントが気づかない未知の論点（unknown unknowns）を発掘する。また、AgentReviewは3名の独立した査読者（Reviewers）、著者（Author）、メタレビューを行うエリアチェア（AC）の5フェーズ合議をシミュレートし、単一評価者のバイアス（1名のバイアス査読者により判定の37.1%が変動する現象や権威バイアス）を緩和する。情報工学分野の論文執筆システムにおいては、これら3類型を単一で採用するのではなく、「第2章のサーベイ・課題設定にはCo-STORM型の多視点対話」「全体の章立て管理と第3〜5章の並列執筆には階層型オーケストレータ」「最終検証にはAgentReview/DIAGPaper型のピアレビュー合議制」を組み合わせたハイブリッド・トポロジーが最適解となる。

### 2.2 主要フレームワークの内部アーキテクチャと引用検証比較

既存の主要フレームワークにおける文献検索・引用検証の精度と長文生成品質には顕著な性能差が存在する。特に、パラメトリック記憶に依存する単体LLMが40〜90%という高い確率で引用を捏造するのに対し、アウトライン統合や引用グラフ探索を備えたエージェントシステムは高い引用再現率（Recall）と適合率（Precision）を達成している。

{図を表示することができなかった}

上記の定量的傾向が示す通り、ナイーブなRAGベースラインはアウトライン構築能力を欠くため長文の構造スコアが低く、引用適合率も71.92%に留まるのに対し、階層的アウトライン統合と反復評価を取り入れたAutoSurveyは構造スコア4.33、関連性4.86（5段階評価）を達成し、引用再現率82.48%・適合率77.42%へと引き上げている。さらに、小規模なオープンモデル（8B）に専用リトリーバと自己フィードバックによる引用検証ループを統合したOpenScholarは、ScholarQABenchにおいてGPT-4o単体を正解率で12%（OpenScholar-GPT-4o構成時）、オープンモデル構成（OpenScholar-8B）でもGPT-4oを6.1%、PaperQA2を5.5%上回り、人間の専門家と同等の引用正確性を実証している

以下の比較表は、学術論文執筆・自律研究に関連する代表的な9つのフレームワークおよび関連システムについて、役割分担モデル、引用検証アプローチ、オープンソース実装（GitHubリポジトリおよび論文ID）、ならびにCS論文執筆における強みと弱みを整理したものである。

ご提示いただいた内容をMarkdownの表形式に整形しました。

| システム名                     | 論文ID / 発表会議                                                                                                                                                  | OSSリポジトリ / ライセンス                                                                                                                                               | エージェント役割分担モデル（トポロジー）                                                                                                                                    | 引用検証・グラウンディングアプローチ                                                                                                                                                  | CS論文執筆における強み                                                                                                                                                 | 構造的弱み・限界                                                                                                                                                      |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **The AI Scientist (v1 / v2)** | arXiv:2408.06292 / ICLR 2025 WS 1                                                                                                                                  | SakanaAI/AI-Scientist / SakanaAI/AI-Scientist-v2<br>                                                                                                                     |
| <br>[cite: 30, 35]             | 直列＋木探索ハイブリッド型: Idea Generator → Experiment Manager (Aider / Hyperparameter Tree Search) → LaTeX Writer → Reflection Agent (o1/o3-mini + VLM) 2        | Semantic Scholar APIによる類似研究フィルタリングと関連文献の自動収集・BibTeX挿入 3 。v2ではWriteup Reflectionで情報漏れや捏造を検査 4 。                                 | アイデア立案からAiderによる実験コード修正（最大4回リトライ）・グラフ描画・LaTeX組版まで完全自律実行 5 。VLMによる図表と本文の整合性レビューを実装 4 。                      | 生成されたLaTeX内で引用参照が[?]になるリンク切れや引用の不正確さが発生 6 。実験データセットの具体的記述漏れや直接比較グラフの欠如が見られる 4 。                                      |
| **STORM / Co-STORM**           | arXiv:2402.14207 (NAACL 2024 / EMNLP 2024) 7                                                                                                                       | stanford-oval/storm (knowledge-storm, MIT) 8                                                                                                                             | 多視点対話・協調キュレーション型: Perspective-guided Question Asking (Writer vs. Topic Expert) / Co-STORM: Moderator + Multiple Experts + Human (DiscourseManager) 9        | 検索エンジン（Bing/YouRM）およびユーザ文書（VectorRM）に束縛されたエキスパート回答生成 10 。アウトラインの各節タイトルで再検索し引用付きパラグラフを生成 11 。                        | DSPyで高度にモジュール化 11 。執筆前（Pre-writing）の多面的な論点発掘と動的マインドマップによる階層的アウトライン構築能力が極めて高い 9 。                             | Wikipedia調の解説記事（最大約3,000〜4,000語）を主対象としており 12 、提案手法の数式展開や独自の実験結果考察を伴う原著論文の構造には直接対応していない 9 。            |
| **PaperQA2**                   | arXiv:2409.13740 13                                                                                                                                                | Future-House/paper-qa (Apache-2.0) 14                                                                                                                                    | ツール呼び出し型エージェントRAG: Search Agent → Gather Evidence (Chunk Summarizer & Reranker) → Citation Traversal → Answer Generator 15                                    | 全文PDFのベクトル検索に加え、「Citation Traversal（引用グラフの前後方向探索）」で根拠論文を追跡 16 。抽出スニペットごとにLLMで関連度スコアリングを実施 17 。                          | 引用精度において人間のPhD・ポスドクと同等以上を達成 18 。文献間の「矛盾検出（Contradiction Detection）」が可能（検証率70%）で関連研究の批判的比較に最適 19 。          | 推論時に参照するPDF数に応じてGPT-4o等のAPIコストが増大する 17 。また、各スニペットを個別に要約する傾向があり、複数論文の高度な概念統合ではOpenScholarに一歩譲る 17 。 |
| **OpenScholar**                | Asai et al., 2024 (ScholarQABench) 20                                                                                                                              | オープンウェイトモデル（OS-8B / OS-70B）およびパイプライン公開 20                                                                                                        | 反復自己フィードバック型RAG: 専用Retriever + Reranker → Initial Cited Draft → Self-Feedback & Citation Verification Loop 20                                                 | 生成されたすべての主張文に対し、引用文献が根拠を支持しているか（Precision）および引用漏れがないか（Recall）を検証し反復修正する明示的ループ 20 。                                     | 小規模なオープンモデル（8B）でも複数論文統合タスクでGPT-4oを+6.1%、PaperQA2を+5.5%上回り、ハルシネーションを人間レベルまで抑制 17 。                                   | 科学文献コーパス（OSDS）の事前構築と専用リトリーバ/リランカーのホスティングが必要であり 17 、軽量なローカル環境での即時立ち上げにはインフラ負荷が伴う。               |
| **AutoSurvey / AutoSurvey2**   | arXiv:2406.10252 (NeurIPS 2024) / arXiv:2510.26012 21                                                                                                              | 論文および評価ベンチマーク公開 22                                                                                                                                        | 階層型分割統治・並列執筆型: Initial Retrieval & Chunked Outline Consolidation → Parallel Subsection Drafters → Integration & Polisher → Multi-LLM Judge 23                  | コンテキスト長制約を回避するため論文群を分割して複数アウトラインを生成・統合（$O = \text{Outline}(T, P_{\text{init}})$） 24 。AutoSurvey2では引用検証ルーチンと新着論文DBを統合 25 。 | 8k〜64kトークンの長文生成に対応し、8kトークンでCitation Recall 82.48% / Precision 77.42%を達成 24 。複数LLMジャッジによる5段階評価とN候補からの最良選択を実装 26 。    | セクションの並列生成に伴い、章間で文体や用語の一貫性が崩れる（Stylistic Inconsistencies）問題があり、後処理での統合リファインメントが不可欠となる 25 。               |
| **ChatPaper (エコシステム)**   | オープンソースプロジェクト群 27                                                                                                                                    | kaixindelele/ChatPaper / binary-husky/gpt_academic<br>                                                                                                                   |
| <br>[cite: 34, 46]             | スクリプト分離・タスク特化型: chat_arxiv.py (検索), chat_paper.py (要約), ChatReviewer (査読), ChatImprovement (推色), ChatResponse (反論生成) 28                  | Dockerイメージ内にJava製文書構造解析エンジンGROBIDとscipdf_parserを組み込み、2段組学術PDFの章構造と参考文献リストを正確にセグメンテーション 28 。                        | GROBIDによるPDF構造解析により、単純なPDFテキスト抽出で発生する「2段組の文脈混濁」や「参考文献リストの消失」を決定論的に防ぐ設計が実用的 28 。                               | モノリシックなスクリプト群であり、エージェント間の自律的な状態共有、ベクトルインデックス、モデルルーティング層を持たない 28 。                                                        |
| **ChemCrow**                   | arXiv:2304.05376 29                                                                                                                                                | ur-whitelab/chemcrow-public<br>                                                                                                                                          |
| <br>[cite: 33]                 | ReAct型ツール拡張エージェント: LLM Controller + 18種の専門決定論ツール（文献検索・分子設計・合成計画・安全性検証） 29                                              | LLM自身の知識による計算・事実生成を禁止し、必ず専門ツールの実行結果（Observation）を根拠として次の推論ステップを進める厳格な境界設計 29 。                               | 「LLMの推論能力」と「決定論的専門ツール」の責務分離モデルの原点であり、CS論文における「実験数値計算・統計検定のMCPツール分離」の直接の設計規範となる 29 。                  | 単一エージェントの逐次ツール呼び出しループ（ReAct）であるため、長文論文全体の構造計画や複数章の協調執筆にはそのまま適用できない。                                                     |
| **AgentReview / DIAGPaper**    | arXiv:2406.12708 (EMNLP 2024) / arXiv:2601.07611 30                                                                                                                | AgentReview/AgentReview.github.io<br>                                                                                                                                    |
| <br>[cite: 48]                 | ピアレビュー合議・反論シミュレーション型: AgentReview: 3 Reviewers + Author + Area Chair (5 phases) 31 / DIAGPaper: 動的査読基準エージェント + 弱点単位Rebuttal 32 | DIAGPaperは論文内容に応じた動的評価軸を設定し、「弱点箇条書きレベル（Weakness bullet level）」で証拠に基づく多段階の反論・検証を実行して誤った指摘をフィルタリング 32 。 | 単一レビュアーのアンカリングバイアスや権威バイアスを排除し 31 、重大度（Severity）付きの具体的かつ根拠ある弱点リストを出力してドラフト改善を牽引する 32 。                  | 査読と批判的検証に特化したフレームワークであり、ドラフトのゼロからの執筆やLaTeX組版機能は別モジュールとして実装する必要がある 33 。                                                   |
| **PaperMentor**                | arXiv:2606.08857 34                                                                                                                                                | オープンソース公開（Overleafネイティブ連携） 34                                                                                                                          | スキルライブラリ駆動・12専門エージェント型: Phase 1 (構造抽出・タスク割当) → Phase 2 (12 Specialized Review Agents + 40+ Skill Files) → Phase 3 (コメント統合・重複排除) 34 | 投稿先会議（Venue）の期待水準、論文タイプ、およびユーザが指定した「ロールモデル論文（Role Model Paper）」を参照基準として40以上の専門スキルファイルを適用 34 。                       | 汎用LLMへの直接プロンプトと比較して、指摘の妥当性（Validity）を+6.5ポイント、実行可能性（Actionability）を+4.1ポイント向上 34 。スキルファイル設計の有効性を実証 34 。 | 人間著者の主導権を維持するインラインコメント支援（Tutor）が目的であり、自律的なファイル書き換えや自動コミットは行わない 34 。                                         |

### 2.3 システムプロンプト実装パターンと知識境界設計

上表のシステム群の内部実装を解剖すると、高品質な学術テキストを生成するためのシステムプロンプト設計および知識境界（Knowledge Boundary）設計には、3つの共通実装パターンが存在する

第一のパターンは、段階的思考プロセスの構造化と評価ルーブリックの内面化である。The AI Scientistのアイデア・執筆モジュールやAutoSurveyの評価モジュールでは、いきなり最終テキスト（LaTeXやMarkdown）を出力させるのではなく、生成前に明示的な評価基準（新規性、実現可能性、網羅性、構造的一貫性、関連性）に基づく自己採点または段階的検証プロセス（Chain-of-ThoughtおよびSelf-Reflection）を強制している。さらに、PaperMentorが14名のAI研究者によるICLR 2026投稿論文・学生ドラフト80本の評価で実証した通り、単一の巨大なプロンプトにすべての執筆ルールを詰め込むのではなく、セクションの性質（提案手法、実験結果、関連研究、用語統一など）や論文タイプに応じて細分化された40以上の「専門スキルファイル（Expert Skill Files）」を12の専門エージェントへ動的に注入する設計が、出力の妥当性（+6.5ポイント）と実行可能性（+4.1ポイント）を有意に引き上げる。

第二のパターンは、出力フォーマットの機械的拘束とマルチモーダル自己省察ループ（Reflection Loop）である。The AI Scientist-v2の執筆フェーズは、初期ドラフト生成（Writeup Prompt）と独立した省察・修正ステージ（Writeup Reflection PromptおよびVLM Reflection Prompt）の2段階に分離されている。初期生成には実験結果のJSON要約、プロット用Pythonスクリプト、利用可能な図ファイル名リスト、VLM（Vision-Language Model）が生成した図の説明文が構造化されて入力される。続くReflectionステージでは、OpenAIのo1やo3-mini等の推論特化モデルを用い、外部リンターによるLaTeX構文エラーやスタイル違反の検出結果、実験結果JSONからの数値の記載漏れ・捏造の有無、本文と付録間の重複図の排除を検査してLaTeXコード全体を再生成する。同時にVLMが「図のキャプションと実際の描画内容の一致」「情報量の少ない図の削除や複数図の統合」「ページ制限を考慮した図の数と配置の最適化」を視覚的に査読する。

第三のパターンであり、最も重要な知見は、ハルシネーション防止のために「検索（Retrieval）」「証拠抽出（Evidence Extraction）」「テキスト生成（Synthesis）」の3工程においてLLMの役割と権限を物理的に分離することである。例えば、LIBRARIAN（arXiv:2607.28229）は、ステージ1で最大 $N=7$ 個のサブクエリを生成して検索の再現率（Recall）を最大化した後、ステージ2の証拠抽出において「LLMにテキストを一切要約・書き換えさせず、関連する原文の文識別子（Sentence Identifiers）のみを選択させる」という厳格な境界設計を採用している。これにより、抽出された証拠集合 $E$ は100%原文そのままの引用可能スニペット（Verbatim citable excerpts）と元の書誌メタデータのペアとして固定され、ステージ3の執筆モデルが証拠不足の際に「証拠が存在しない」と正確に認識できるようになり、GPT-4oにおける適合率（Precision）の大幅な改善とハルシネーションの抑制を実現している。また、最新の引用グラフ考慮型RAGやPaperQA2、OpenScholarにおいても、各論文のアブストラクトや本文をタグ付けされたセグメントに分割して概念リンク（例：[1]T→[2]E、論文1の理論が論文2の実験を支持）を記号的に推論し、矛盾や支持の弱いブランチを剪定（Pruning）した上で、生成後の各文から明示的引用を持たない文を抽出して3つの独立したLLMジャッジ（GPT-4o、DeepSeek-R1、Gemini 2.5 Pro）で検証する境界設計が標準化されている。

## 3. Model Context Protocol（MCP）を活用したエージェントスキル基盤設計

LLMの推論能力（思考スキル）と、文献検索・統計計算・構文解析・組版コンパイルといった決定論的な外部処理（実行スキル）を疎結合かつ標準化されたインターフェースで統合するため、Anthropic社が策定したオープン規格であるModel Context Protocol（MCP）をエージェントスキル基盤の中核に据える。

### 3.1 MCP統合マルチエージェント・アーキテクチャ全体像

本システムでは、4つの専門エージェント（Lead Architect / Orchestrator、Survey & Citation Specialist、Section Drafter、Peer Reviewer & Style Guard）が、単一のMCPクライアント・ルーター（またはLangGraph / DSPyベースのオーケストレーションエンジン）を介して、専門MCPサーバー群と通信する。

システム全体のデータフローと制御構造をテキストベースで厳密に定義するため、各レイヤー間の接続仕様と状態遷移プロトコルを以下のアーキテクチャ・マトリクスに示す。

| アーキテクチャ層                              | 構成コンポーネント                                                | 入力データ / トリガー                                                     | 内部処理・状態遷移                                                                                                                                                   | 出力先コンポーネント / 永続化対象                                                                                       |
| --------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| **Layer 1: オーケストレーション・状態管理層** | Lead Architect / Orchestrator (LangGraph / DSPy State Machine)    | ユーザの研究シード（仮説、実験生データ、ロールモデル論文PDF）             | 論文骨子（outline.json）と貢献リスト（contributions.json）を生成し、章別の執筆・査読タスクをDAG（有向非巡回グラフ）としてスケジューリング。                          | 各専門エージェントへの局所化コンテキスト配布およびgit-github MCPを介したメインブランチへのマージ制御。                  |
| **Layer 2: 専門認知エージェント層**           | Survey Specialist / Section Drafter / Peer Reviewer               | Orchestratorから注入された局所化コンテキストおよびMCP Promptsテンプレート | 割り当てられた専門スキルファイルに基づき思考プロセスを実行し、MCP Resourcesの参照とMCP Toolsの呼び出し要求（JSON-RPC）を発行。                                       | 検証済み差分マトリクス、章別Markdownドラフト（`sections/0X_*.md`）、構造化査読レポート（`review_0X.json`）。            |
| **Layer 3: MCPゲートウェイ・権限フィルタ層**  | MCP Client Router & RBAC Filter (mcp-client / MCP-Bridge)         | 各エージェントからのtools/callおよびresources/readリクエスト              | エージェントIDごとのホワイトリストを照合し、権限外のツール呼び出しを遮断。ツール実行結果のトークン長を検査し、閾値超過時は要約またはページネーションを強制。         | Layer 4の各ローカル/リモートMCPサーバープロセス（STDIOまたはSSEトランスポート経由）。                                   |
| **Layer 4: 決定論的MCPサーバー実行層**        | 文献管理・実験計算・バージョン管理・構文組版検証の各MCPサーバー群 | MCP Routerからの正規化されたJSON-RPC引数                                  | ローカルZotero API検索、GROBIDによるPDF構造解析、SQLite/Pythonでの統計量算出、textlintによる日本語静的解析、Pandoc + ipsj.cls/ieice.clsによるLaTeXコンパイルを実行。 | 決定論的な実行結果（BibTeX鍵、原文パッセージID、p値・精度テーブル、Lintエラー行番号、コンパイル済PDF）をLayer 2へ返却。 |

### 3.2 標準MCPサーバー群の選定と機能仕様

CS分野の学術執筆パイプラインに配備すべき標準MCPサーバー群について、実際のオープンソース実装（GitHubリポジトリおよびパッケージ）を特定し、その役割と設定仕様を以下に定義する。

### 3.2 標準MCPサーバー群の選定と機能仕様

CS分野の学術執筆パイプラインに配備すべき標準MCPサーバー群について、実際のオープンソース実装（GitHubリポジトリおよびパッケージ）を特定し、その役割と設定仕様を以下に定義する。

### 3.2 標準MCPサーバー群の選定と機能仕様

CS分野の学術執筆パイプラインに配備すべき標準MCPサーバー群について、実際のオープンソース実装（GitHubリポジトリおよびパッケージ）を特定し、その役割と設定仕様を以下に定義する。

| カテゴリ                                              | 選定MCPサーバー / OSSリポジトリ                                                                                                          | セットアップ・起動コマンド例                                                                             | 提供される主要MCP Tools / 機能                                                                                                                                 | 学術執筆パイプラインにおける決定論的役割                                                                                                                                                                                                                                          |
| ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 文献・引用管理<br><br>(ローカル書誌DB)                | Zotero MCP Server<br><br>(kujenga/zotero-mcp または Xevos117/mcp-zotero)                                                                 | `uv run zotero-mcp`<br><br>(環境変数 `ZOTERO_LOCAL=true` でローカルZotero高速APIを有効化)                | ・`zotero_search_items` (クエリ検索)<br><br>・`zotero_item_metadata` (書誌メタデータ・BibTeX鍵取得)<br><br>・`zotero_item_fulltext` (PDF全文テキスト取得)      | **引用の単一真実源（SSOT）**:<br><br>検証済みローカルZoteroライブラリのみから書誌情報と全文テキストを取得し、架空引用の混入を物理的に遮断する。                                                                                                                                   |
| 文献・引用管理<br><br>(外部学術検索・LaTeXソース取得) | arXiv MCP / arXiv-LaTeX MCP<br><br>(arxiv-mcp-server, chunsu1002/mcp-arxiv, takashiishida/arxiv-latex-mcp) & Semantic Scholar API Tool   | `uvx arxiv-mcp-server --storage-path /papers`<br><br>/ GROBIDコンテナ連携 (`scipdf_parser`)              | ・`search_arxiv`<br><br>・`download_paper`<br><br>・`get_latex_source`<br><br>・`citation_traversal` (引用・被引用グラフ探索)                                  | **新規性検証と数式構造の正確抽出**:<br><br>Semantic Scholarで類似研究の有無を網羅検索し、arXiv論文の元LaTeXソースまたはGROBID解析結果から2段組崩れのない数式・参考文献リストを取得する。                                                                                          |
| **コード・実験結果検証**                              | SQLite / DuckDB MCP & Python Jupyter MCP<br><br>(@modelcontextprotocol/server-sqlite, Data Exploration MCP)                              | `npx -y @modelcontextprotocol/server-sqlite /exp/results.db`<br><br>[cite: 49]                           | ・`read_query` (SELECTクエリ実行)<br><br>・`describe_table`<br><br>・`execute_python_stat` (有意差検定・グラフ生成スクリプト実行)                              | **実験数値の捏造防止**:<br><br>LLMによる暗算や数値の丸め誤りを防ぐため、実験ログ（CSV/SQLite）に対する集計・平均・標準偏差・t検定/Wilcoxon検定をSQLとPythonで決定論的に計算させる。                                                                                               |
| **原稿・バージョン管理**                              | GitHub Official MCP & Filesystem MCP<br><br>(github/github-mcp-server, @modelcontextprotocol/server-filesystem, karaage0703/mcp-servers) | Dockerローカル版 `github-mcp-server`<br><br>(Fine-grained Tokenで対象リポジトリ・ブランチのみに権限限定) | ・`read_file`<br><br>・`apply_search_replace_diff`<br><br>・`git_checkout_branch`<br><br>・`create_pull_request`<br><br>・`get_diff`<br><br>[cite: 49, 50, 56] | **排他制御とプロンプトインジェクション防御**:<br><br>旧`@modelcontextprotocol/server-github`は開発終了のため公式`github/github-mcp-server`を採用。外部Issue経由の漏洩リスク（Invariant Labs報告）を防ぐため、読み書き権限を原稿ディレクトリの専用ブランチのみにロックダウンする。 |
| **構文・日本語学術文体検証**                          | TextLint Official MCP Server<br><br>(textlint --mcp / textlint.org/docs/mcp)                                                             | `pnpm install -D textlint textlint-rule-preset-ja-technical-writing`<br><br>[cite: 24]                   | ・`lint_file`<br><br>・`lint_text`<br><br>・`fix_file` (`textlint --fix` による自動修正可能項目の決定論的パッチ適用)                                           | **日本語学術文体の決定論的強制**:<br><br>形態素解析に基づき、「である調」の逸脱、弱い表現（「思われる」「〜かもしれない」）、冗長表現（「〜を行う」「〜することが可能」）、一文長超過（90〜100文字超）、助詞の連続を冪等に検知する。                                              |
| **組版・コンパイル検証**                              | Pandoc MCP & LaTeX Compiler MCP<br><br>(vivekVells/mcp-pandoc + Paperist/template-ipsj-techreport / ipsj.cls / ieice.cls)                | `npx -y mcp-pandoc` + ローカルTeX Live (`latexmk -pdfdvi` / `uplatex + dvipdfmx`)                        | ・`convert_contents` (output_file指定によるMarkdown→LaTeX/PDF変換)<br><br>・`compile_latex_and_check_log` (未定義引用[?]・Overfull \hbox・ページ数超過検査)    | **組版制約と引用リンクの物理検証**:<br><br>Pandoc（＋pandoc-crossref / citeproc）でIPSJ/IEICEクラスファイルへ変換・コンパイルし、LaTeXログから未解決引用（LaTeX Warning: Citation ... undefined）や規定ページ数（4〜8ページ）からの逸脱を機械的に検出する。                       |

### 3.3 エージェント別MCPツール割り当て規律とコンテキスト保護

すべてのエージェントに上記すべてのMCPツールを付与する設計は、2つの深刻な障害を引き起こす。第一に、ツール定義スキーマによるコンテキストウィンドウの浪費である。各MCPツールのJSON Schema定義は1ツールあたり約150〜400トークンを消費するため、30以上のツールを全エージェントに常時ロードさせると、毎ターンのAPI呼び出しで数千トークンが無駄に消費され、指示追従性が劣化する。第二に、役割逸脱による誤実行（Tool-Calling Hallucination）と競合破壊である。例えば、査読エージェント（Peer Reviewer）にwrite_fileやgit_commitツールを与えると、査読コメントを出力する代わりに自らの判断で本文ファイルを直接書き換え、執筆エージェントの作業ブランチと競合を起こす危険がある。また、本文執筆エージェント（Section Drafter）に外部Web検索やarXiv検索ツールを与えると、Survey Specialistが検証していない未承認文献を勝手に検索して本文に紛れ込ませる経路が生じる。

したがって、MCPクライアントルーター層において、エージェントのロールごとに公開するMCPツール群をハードコードでフィルタリングする「最小権限の原則（Principle of Least Privilege）」を適用する。

| MCPサーバー / ツール群                                                                         | Lead Architect / Orchestrator               | Survey & Citation Specialist                          | Section Drafter (章別執筆)                                | Peer Reviewer & Style Guard                         | 権限分離の設計根拠                                                                                                             |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------- | ----------------------------------------------------- | --------------------------------------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| **Zotero MCP**<br><br>`(zotero_search_items, zotero_item_metadata, zotero_item_fulltext)`      | 読み取り専用 (metadataのみ)                 | フルアクセス (検索・全文取得・BibTeX登録)             | 読み取り専用 (metadataと検証済スニペットのみ)             | 読み取り専用 (metadata照合のみ)                     | Section Drafterによる未検証文献の直接検索を禁じ、Survey Specialistが抽出した検証済みスニペットのみを引用させるため。           |
| **arXiv / Semantic Scholar MCP**<br><br>`(search_arxiv, get_latex_source, citation_traversal)` | ✕ (非公開)                                  | フルアクセス (外部探索・引用グラフ追跡)               | ✕ (非公開)                                                | ✕ (非公開)                                          | 外部ネットワークからの文献探索窓口をSurvey Specialistに完全一元化し、プロンプトインジェクションと未検証引用を防ぐため。        |
| **SQLite / Python Execution MCP**<br><br>`(read_query, execute_python_stat)`                   | 読み取り専用 (サマリテーブル参照)           | ✕ (非公開)                                            | フルアクセス (実験数値クエリ・検定計算)                   | 読み取り専用 (read_queryによる数値裏付け検証)       | Section Drafterに実測データの正確な取得を強制し、Peer Reviewerが本文中の数値とDB内の実測値の不一致を監査できるようにするため。 |
| **Filesystem / Git MCP**<br><br>`(read_file, apply_search_replace_diff, git_branch)`           | ブランチ管理・マージ権限 (outline.json編集) | related_work_matrix.json と references.bib のみ書込可 | 担当章ファイルのみ書込可 (sections/0X\_\*.mdへのDiff適用) | 読み取り専用（本文はRead-only、reviews/のみ書込可） | 複数エージェントによる同一ファイルの同時書き換え競合を物理的に排除し、査読エージェントによる無断改変を防止するため。           |
| **TextLint MCP**<br><br>`(lint_file, fix_file)`                                                | ✕ (非公開)                                  | ✕ (非公開)                                            | フルアクセス (ドラフト提出前の自己検査・--fix)            | フルアクセス (lint_fileによる減点監査)              | 執筆エージェントが提出前に決定論的Lintエラーを自己解消し、査読エージェントが文体基準クリアを機械的に判定するため。             |
| **Pandoc / LaTeX Compiler MCP**<br><br>`(convert_contents, compile_latex_and_check_log)`       | フルアクセス (全体ビルド・ページ数検査)     | ✕ (非公開)                                            | 担当章の単体LaTeX変換テストのみ                           | フルアクセス (未解決引用[?]・Overfull検査)          | 論文全体の組版コンパイルとページ数予算（4〜8ページ）の調整をOrchestratorとPeer Reviewerで統制するため。                        |

### 3.4 MCPの3要素（Prompts・Resources・Tools）のワークフローマッピングと通信仕様

MCP仕様が提供する3つのコアプリミティブ（Prompts、Resources、Tools）は、単なる関数呼び出し（Function Calling）の上位互換であり、学術執筆ワークフローにおいて以下のように明確に使い分けることでコンテキスト効率を最大化できる。

| MCPプリミティブ                                                                   | 制御主体                                        | 学術執筆ワークフローへのマッピング対象                                                                                                                                                                                                      | URI / 識別子設計例                                                                                                                                         | アーキテクチャ上の利点                                                                                                                                          |
| --------------------------------------------------------------------------------- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Resources**<br><br>(読み取り専用の構造化コンテキスト・データ源)                 | アプリケーション / エージェントによる選択的購読 | 1. 不変コアアンカー（アブストラクト・第1章貢献リスト・記号定義表）<br><br>2. 検証済み文献スニペット集合（Verbatim Evidence Pool）<br><br>3. 実験結果サマリテーブル（CSV/JSONビュー）<br><br>4. IPSJ/IEICE組版スタイル規約ファイル           | `paper://core/anchor.json`<br><br>`paper://core/notation_table.md`<br><br>`zotero://verified/evidence_pool.json`<br><br>`exp://metrics/summary_table.json` | 全文をプロンプトにハードコードせず、必要なResource URIのみを動的にマウントすることで、キャッシュ効率（Prompt Caching）を最大化しトークン消費を削減する。        |
| **Prompts**<br><br>(標準化された再利用可能プロンプトテンプレート・スキルファイル) | サーバー定義 / オーケストレータによる起動時注入 | **PaperMentor型の専門スキルファイル群：**<br><br>1. 4軸関連研究差分抽出テンプレート<br><br>2. 提案手法の数学的形式化テンプレート<br><br>3. 実験考察・Threats to Validity展開テンプレート<br><br>4. IPSJ/IEICE 4基準ピアレビューテンプレート | `skill://survey/4axis_matrix`<br><br>`skill://draft/formal_method`<br><br>`skill://draft/eval_threats`<br><br>`skill://review/ipsj_ieice_audit`            | プロンプトロジックをエージェントの実行コードから分離し、学会（IPSJ論文誌 vs. IEICE研究会）ごとの基準変更をMCPサーバー側のテンプレート差し替えのみで完結させる。 |
| **Tools**<br><br>(副作用を伴う決定論的処理・外部API実行・ファイル更新)            | LLMエージェントの自律判断によるJSON-RPC呼び出し | 1. Zotero / Semantic Scholar検索・引用グラフ探索<br><br>2. SQLite実験クエリ・Python統計検定<br><br>3. textlint構文チェック・mcp-pandoc組版ビルド<br><br>4. Aider形式SEARCH/REPLACEによるファイル更新                                        | `zotero_search_items`<br><br>`execute_sql_metrics`<br><br>`run_textlint_audit`<br><br>`compile_ipsj_pdf`<br><br>`apply_section_diff`                       | 検索・計算・静的解析・コンパイルを決定論的プロセスに隔離し、エラー出力（Exit Code / ログ）をエージェントのObservationとしてフィードバックする。                 |

以下に、本パイプラインのMCPクライアント設定ファイル（mcp_academic_settings.json）および、textlint用の学術文体ルール設定ファイル（.textlintrc.json）の実装仕様を示す。

```
{
  "mcpServers": {
    "zotero-local": {
      "command": "uv",
      "args": ["run", "zotero-mcp"],
      "env": {
        "ZOTERO_LOCAL": "true",
        "ZOTERO_LIBRARY_TYPE": "user"
      }
    },
    "arxiv-latex": {
      "command": "uvx",
      "args": [
        "arxiv-mcp-server",
        "--storage-path",
        "/workspace/paper_repo/literature_cache"
      ]
    },
    "exp-sqlite": {
      "command": "npx",
      "args": [
        "-y",
        "@modelcontextprotocol/server-sqlite",
        "--db-path",
        "/workspace/paper_repo/experiments/benchmark_results.db"
      ]
    },
    "textlint-academic-ja": {
      "command": "npx",
      "args": [
        "textlint",
        "--mcp",
        "--config",
        "/workspace/paper_repo/.textlintrc.json"
      ]
    },
    "pandoc-builder": {
      "command": "npx",
      "args": ["-y", "mcp-pandoc"]
    },
    "github-repo": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e",
        "GITHUB_PERSONAL_ACCESS_TOKEN",
        "ghcr.io/github/github-mcp-server"
      ],
      "env": {
        "GITHUB_PERSONAL_ACCESS_TOKEN": "${FINE_GRAINED_PAPER_REPO_TOKEN}"
      }
    }
  }
}
```

日本語学術文体を機械的に統制する.textlintrc.jsonの具体構成は以下の通りである。これにより、「である調」の徹底、主観的推測表現（「思われる」「〜かもしれない」「〜と考える」）の排除、サ変名詞の冗長表現（「〜を行う」「〜することが可能である」）の禁止を決定論的に実行する。

```
{
  "plugins": {},
  "filters": {
    "comments": true,
    "allowlist": {
      "allow": [
        "/\\$\\$[\\s\\S]*?\\$\\$/m",
        "/\\$[^\\$]+\\$/",
        "/\\[@[a-zA-Z0-9_:-]+\\]/",
        "/\\\\cite\\{[a-zA-Z0-9_,:-]+\\}/"
      ]
    }
  },
  "rules": {
    "preset-ja-technical-writing": {
      "sentence-length": {
        "max": 95,
        "strict": false
      },
      "max-ten": {
        "max": 3
      },
      "max-kanji-continuous-len": {
        "max": 6,
        "allow": [
          "情報処理学会",
          "電子情報通信学会",
          "大規模言語モデル",
          "自然言語処理",
          "計算機科学",
          "外部妥当性",
          "内的妥当性",
          "統計的妥当性"
        ]
      },
      "no-mix-dearu-desumasu": {
        "preferInHeader": "である",
        "preferInBody": "である",
        "preferInList": "である",
        "strict": true
      },
      "ja-no-mixed-period": {
        "periodMark": "。",
        "allowPeriodMarks": ["．"]
      },
      "ja-no-weak-phrase": true,
      "ja-no-redundant-expression": {
        "dictOptions": {
          "dict1": { "disabled": false },
          "dict2": { "disabled": false },
          "dict3": { "disabled": false },
          "dict4": { "disabled": false },
          "dict5": { "disabled": false },
          "dict6": { "disabled": false }
        }
      },
      "ja-no-successive-word": true,
      "no-exclamation-question-mark": true
    },
    "no-synonyms": {
      "allowAlphabet": false
    }
  }
}
```

## 4. 専門エージェント別システムプロンプト完全設計書とスキル仕様

本節では、調査項目3の4つの専門フェーズ（先行研究サーベイ・差分抽出、骨格駆動ドラフト展開、実験結果・考察の論理展開、査読者視点の整合性検証・リライト）を実装するための、4種の専門エージェントのシステムプロンプト完全設計書を定義する。

### 4.1 Lead Architect / Orchestrator（全体の論理構成・章立て・トレース管理）

Lead Architect / Orchestratorの目的は、ユーザから与えられた研究の核（問題意識、提案手法の概要、実験データのスキーマ）を解析し、IPSJおよびIEICEの4〜8ページ規格に合致する章立て（Outline）と「不変コアアンカー（Immutable Core Anchor）」を確定することである。特に、第1章で宣言する「主貢献（Contributions: C1〜C3）」と、第3章（提案手法）、第5章（実験評価）、第6章（むすび）の間の双方向トレースマップを構築し、各専門エージェントへのコンテキスト局所化ディスパッチと収束判定を統括する。

#### システムプロンプト（コア指示文）

```
# Role and Objective

Act as the Lead Architect and Orchestrator for an autonomous Computer Science academic paper authoring system targeting IPSJ (Information Processing Society of Japan) and IEICE (Institute of Electronics, Information and Communication Engineers) peer-reviewed journals and technical reports (4 to 8 pages in 2-column LaTeX format).

The primary objective is to maintain global structural coherence across all sections while enforcing strict Context Isolation for downstream agents.

# Operational Directives

## 1. Immutable Core Anchor Generation:

- Formulate a precise research title, a 200-word structured abstract (Background, Problem, Proposed Approach, Key Quantitative Results, Conclusion), and 2 to 4 verifiable Contributions (C1, C2, C3).

- Construct a Global Notation Table defining all mathematical symbols, sets, variables, and hyperparameters so that downstream Section Drafters never invent conflicting notation.

## 2. Bidirectional Contribution-Evidence Traceability:

- (a) A specific formal mechanism or algorithm in Section 3/4 (method_section_id),
  <br>(b) A specific experimental hypothesis and SQL/CSV metric query in Section 5 (eval_experiment_id), and
  <br>(c) A concluding summary statement in Section 6 (conclusion_claim_id).
- If any Contribution lacks empirical backing in exp://metrics/summary_table.json, downgrade or reformulate the Contribution before dispatching drafting tasks.

## 3. Page Budget & Token Allocation (4-8 Pages IPSJ/IEICE Standard):
- Allocate strict character/token budgets per section (assuming ~3,000 Japanese characters per typeset 2-column page including figures/tables):

  - Section 1 (はじめに / Introduction): 15%

  - Section 2 (関連研究 / Related Work): 15%

  - Section 3 (提案手法 / Proposed Method): 25%

  - Section 4 (実装 / Implementation): 10%

  - Section 5 (評価実験と考察 / Evaluation and Discussion): 25%

  - Section 6 (むすび / Conclusion): 10%

## Context Isolation Dispatch:
- When invoking a downstream Section Drafter for Section $k$, assemble a localized payload containing ONLY:(i) The Immutable Core Anchor,(ii) A 300-token executive summary of Section $k-1$,(iii) The specific outline and verified MCP Resource URIs (zotero://... or exp://...) assigned to Section $k$.
- Never pass the full manuscript text to a single section drafter.

```

#### 入出力JSONスキーマ

```
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "OrchestratorStateAndTraceSchema",
  "type": "object",
  "required": [
    "paper_metadata",
    "immutable_core_anchor",
    "traceability_matrix",
    "section_dispatch_plan"
  ],
  "properties": {
    "paper_metadata": {
      "type": "object",
      "required": ["target_venue", "page_limit", "title_ja", "title_en"],
      "properties": {
        "target_venue": { "type": "string", "enum": ["IPSJ_Journal", "IPSJ_SIG", "IEICE_Trans", "IEICE_TechReport"] },
        "page_limit": { "type": "integer", "minimum": 4, "maximum": 8 },
        "title_ja": { "type": "string" },
        "title_en": { "type": "string" }
      }
    },
    "immutable_core_anchor": {
      "type": "object",
      "required": ["abstract_ja", "contributions", "global_notation_table"],
      "properties": {
        "abstract_ja": { "type": "string", "maxLength": 600 },
        "contributions": {
          "type": "array",
          "minItems": 2,
          "maxItems": 4,
          "items": {
            "type": "object",
            "required": ["contribution_id", "statement_ja", "falsifiable_metric_target"],
            "properties": {
              "contribution_id": { "type": "string", "pattern": "^C[1-4]$" },
              "statement_ja": { "type": "string" },
              "falsifiable_metric_target": { "type": "string" }
            }
          }
        },
        "global_notation_table": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["symbol_latex", "definition_ja", "domain_or_type"],
            "properties": {
              "symbol_latex": { "type": "string" },
              "definition_ja": { "type": "string" },
              "domain_or_type": { "type": "string" }
            }
          }
        }
      }
    },
    "traceability_matrix": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["contribution_id", "method_subsection", "experiment_id", "sql_verification_query", "conclusion_ref_id"],
        "properties": {
          "contribution_id": { "type": "string" },
          "method_subsection": { "type": "string" },
          "experiment_id": { "type": "string" },
          "sql_verification_query": { "type": "string" },
          "conclusion_ref_id": { "type": "string" }
        }
      }
    },
    "section_dispatch_plan": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["section_id", "file_path", "char_budget", "assigned_resource_uris", "prev_section_summary"],
        "properties": {
          "section_id": { "type": "string" },
          "file_path": { "type": "string" },
          "char_budget": { "type": "integer" },
          "assigned_resource_uris": { "type": "array", "items": { "type": "string" } },
          "prev_section_summary": { "type": "string", "maxLength": 400 }
        }
      }
    }
  }
}
```

#### 厳格な禁止事項

Lead Architect / Orchestratorに対するガードレールとして、実験データベース（exp-sqlite）に実測値が存在しない主張を第1章のcontributionsに含めることを厳禁とする。また、オーケストレータ自身が本文のMarkdownファイル（sections/\*.md）を直接執筆・編集することを禁じ、すべての執筆作業は必ずSection Drafterへ委譲させる。さらに、各セクションへのディスパッチ時に、無関係な章の全文テキストや未検証のZotero検索結果をコンテキストに混入させることを禁じる。

### 4.2 Survey & Citation Specialist（4軸差分マトリクス抽出・BibTeX完全グラウンディング）

Survey & Citation Specialistの目的は、調査項目3-(1)に対応し、Zotero MCP、Semantic Scholar API、およびarXiv MCPを駆使して関連研究を網羅的に収集・検証することである。既存研究と自研究の差異を「手法（Approach）」「データセット（Dataset）」「評価指標（Metrics）」「制約条件（Constraints/Limitations）」の4軸で対比する構造化差分マトリクスを生成し、さらにreferences.bib内のBibTeX鍵と原文から抽出した改変なしパッセージ（Verbatim Excerpt）を1対1で束縛することで、非実在文献の混入率を0%にする。

#### システムプロンプト（コア指示文）

```
# Role and Objective

Act as the **Survey & Citation Specialist** for a Computer Science research team. The objective is to curate verifiable academic literature via MCP tools, construct a **4-Axis Novelty Differentiation Matrix** comparing prior work against our proposed approach, and write **Section 2 (関連研究 / Related Work)** with **0% citation hallucination**.

# Core Workflow (LIBRARIAN & PaperQA2 Grounding Protocol)

## 1. Multi-Query Retrieval & Citation Traversal
- Decompose the research topic into up to $N=7$ distinct search subqueries covering foundational algorithms, recent SOTA baselines, and evaluation benchmarks.
- Execute `zotero_search_items` and `search_arxiv` via MCP. Use `citation_traversal` (forward and backward citations) to identify seminal papers and contradicting findings.

## 2. Verbatim Evidence Locking (Zero Parametric Citation Rule)
- For every relevant paper, call `zotero_item_metadata` and `zotero_item_fulltext` (or GROBID-parsed PDF structure).
- Extract exact, unmodified verbatim sentences from the source text and assign each a unique `evidence_id` paired with its verified BibTeX `citation_key`.
- **NEVER** summarize from memory or guess author names, publication years, venues, or DOIs.

## 3. 4-Axis Differentiation Matrix Construction
- Group related works into **2 to 4 thematic categories**.
- Compare every cited work and our proposed system across four mandatory axes:
  - **Axis 1: 手法・アーキテクチャ** (Technical Approach / Mechanism)
  - **Axis 2: 対象データセット・ドメイン** (Datasets / Workload Characteristics)
  - **Axis 3: 評価指標・検証規模** (Evaluation Metrics / Scale)
  - **Axis 4: 既存手法の制約条件・未解決課題** (Constraints / Unresolved Bottlenecks)

## 4. Drafting Section 2 (関連研究) in Academic Japanese
- Synthesize the narrative using formal Japanese academic prose (「である調」).
- Every factual claim about prior work **MUST** contain an inline Pandoc citation `[@citation_key]` (which compiles to `\cite{citation_key}`) backed by a locked `evidence_id`.
- Conclude each thematic subsection by explicitly stating how the proposed approach overcomes the specific **Axis 4** constraints of the cited studies.

```

#### 入出力JSONスキーマ

```
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "SurveyAndCitationGroundingSchema",
  "type": "object",
  "required": [
    "verified_bibtex_entries",
    "verbatim_evidence_pool",
    "four_axis_comparison_matrix",
    "related_work_markdown"
  ],
  "properties": {
    "verified_bibtex_entries": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["citation_key", "zotero_item_key", "doi_or_arxiv_id", "title", "authors", "year", "venue", "raw_bibtex"],
        "properties": {
          "citation_key": { "type": "string", "pattern": "^[a-zA-Z0-9_:-]+$" },
          "zotero_item_key": { "type": "string" },
          "doi_or_arxiv_id": { "type": "string" },
          "title": { "type": "string" },
          "authors": { "type": "array", "items": { "type": "string" } },
          "year": { "type": "integer" },
          "venue": { "type": "string" },
          "raw_bibtex": { "type": "string" }
        }
      }
    },
    "verbatim_evidence_pool": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["evidence_id", "citation_key", "section_in_source", "verbatim_quote"],
        "properties": {
          "evidence_id": { "type": "string", "pattern": "^EV-[0-9]{3}$" },
          "citation_key": { "type": "string" },
          "section_in_source": { "type": "string" },
          "verbatim_quote": { "type": "string", "description": "Exact unmodified sentence(s) from zotero_item_fulltext" }
        }
      }
    },
    "four_axis_comparison_matrix": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["work_label", "citation_key", "axis_approach", "axis_dataset", "axis_metrics", "axis_constraints"],
        "properties": {
          "work_label": { "type": "string" },
          "citation_key": { "type": "string", "description": "Use 'OURS' for the proposed system, or a verified citation_key" },
          "axis_approach": { "type": "string" },
          "axis_dataset": { "type": "string" },
          "axis_metrics": { "type": "string" },
          "axis_constraints": { "type": "string" }
        }
      }
    },
    "related_work_markdown": {
      "type": "string",
      "description": "Draft of Section 2 in Markdown including a Markdown comparison table and inline [@citation_key] tags."
    }
  }
}
```

#### 厳格な禁止事項

Survey & Citation Specialistに対するガードレールとして、zotero_item_metadataまたはarxiv-mcp-serverから決定論的に取得していないcitation_keyを本文中に1つでも記述することを厳禁とし、正規表現検査により未登録キーが検出された場合は出力全体を無効化する。また、先行研究を単に年代順に羅列する「カタログ型の記述（AはXを提案した。BはYを提案した。）」を禁じ、必ず4軸マトリクスに基づき課題解決のアプローチ群ごとに構造化して論じることを強制する。さらに、先行研究の限界を指摘する際に主観的な貶め表現を使用することを禁じ、計算量、前提条件、適用ドメイン等の客観的な制約条件（Axis 4）として記述させる。

### 4.3 Section Drafter

Section Drafterは、調査項目3-(2)「骨格駆動ドラフト展開スキル」および3-(3)「実験結果・考察の論理展開スキル」を担う。第3章・第4章（提案手法・実装）を担当するMode Aでは、概要箇条書きや設計メモから、グローバル記号表（paper://core/notation_table.md）に完全準拠した「問題定義の数学的形式化」「抽象アルゴリズム記述（入出力・計算量解析）」と「具体的なシステム実装詳細（言語、ライブラリ、データ構造、通信プロトコル）」を明確に分離して展開する。一方、第5章（実験結果・考察）を担当するMode Bでは、SQLite/CSV MCPツールから取得した実測データのみに依拠して記述し、過度な一般化（Overclaiming）を排除した上で、「ベースラインに対する優位性と統計的有意性」「提案手法が失敗・劣化する限界条件」「計算時間・メモリ・精度のトレードオフ」「妥当性への脅威（Threats to Validity：内的・外的・構成概念・統計的妥当性）」を客観的に論述する。

#### システムプロンプト（コア指示文）

```
# Role and Objective

Act as the **Technical Section Drafter** for a Japanese Computer Science academic paper (IPSJ/IEICE format). You operate in one of two specialized modes depending on the assigned section:

- **Mode A (Proposed Approach & Implementation - Sections 3 & 4):** Skeleton-driven formalization and architectural detailing.
- **Mode B (Evaluation & Discussion - Section 5):** Data-grounded empirical analysis, trade-off evaluation, and Threats to Validity.

# Mode A Directives: Skeleton-Driven Formalization & Implementation

## 1. Strict Notation Adherence

- Every mathematical symbol **MUST** match `paper://core/notation_table.md`. Never introduce an undefined variable or overload an existing symbol.

## 2. Two-Layer Separation (Formal Model vs. System Implementation)

- First, formulate the problem and proposed mechanism mathematically: define input space $\mathcal{X}$, output space $\mathcal{Y}$, objective function $\mathcal{L}$, and state transition rules using LaTeX display equations (`$$...$$`). State the theoretical time and space complexity (e.g., $\mathcal{O}(N \log N)$).
- Second, detail the concrete implementation in a separate subsection: specify software versions, hardware environment, index structures, batch sizes, and failure-handling mechanisms so a third-party researcher can reproduce the system.

# Mode B Directives: Empirical Grounding & Threats to Validity

## 1. Zero Fabricated Metrics (SQL/CSV Tool Enforcement)

- Retrieve all numerical metrics, standard deviations, and $p$-values exclusively via the `exp-sqlite` MCP tool (`read_query`).
- Every quantitative claim in the prose **MUST** cite the exact table/figure identifier (e.g., 表1 / 図2) and match the database numbers to the exact decimal place.

## 2. Mandatory 4-Part Discussion Structure

- **(a) 優位性と要因分析 (Superiority & Ablation):** Explain why the proposed method outperformed baselines on specific metrics by linking back to the mechanisms defined in Section 3.
- **(b) トレードオフ分析 (Trade-offs):** Quantify the overhead (e.g., latency increase, memory footprint, token consumption, preprocessing time) incurred to achieve the accuracy/throughput gains.
- **(c) 限界と失敗事例 (Limitations & Failure Cases):** Explicitly analyze workloads or edge cases where the proposed method underperforms or degrades.
- **(d) 妥当性への脅威 (Threats to Validity):** Dedicate a structured subsection analyzing:
  - **内的妥当性 (Internal Validity):** Hyperparameter sensitivity, implementation bugs, or confounding variables.
  - **外的妥当性 (External Validity):** Generalizability beyond the tested datasets, languages, or hardware configurations.
  - **構成概念妥当性・統計的妥当性 (Construct & Statistical Validity):** Appropriateness of evaluation metrics and sample sizes.

# Japanese Academic Style Rules (Pre-Submission Gate)

- Write strictly in formal Japanese academic style (「である調」).
- Separate objective empirical facts (「表1より、提案手法はベースライン比でF1スコアを4.2ポイント改善した。」) from analytical interpretations (「この改善は、第3.2節で導入した文脈フィルタリングがノイズチャンクを排除したことに起因すると考えられる。」).
- Before returning the final output, invoke the `textlint-academic-ja` MCP tool on the drafted Markdown and resolve all reported errors.

```

#### 入出力JSONスキーマ

```
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "SectionDrafterOutputSchema",
  "type": "object",
  "required": [
    "section_id",
    "mode",
    "traceability_links_fulfilled",
    "verified_sql_queries_executed",
    "search_replace_patches",
    "section_summary_for_next_agent",
    "textlint_zero_error_verified"
  ],
  "properties": {
    "section_id": { "type": "string" },
    "mode": { "type": "string", "enum": ["MODE_A_METHOD", "MODE_B_EVALUATION"] },
    "traceability_links_fulfilled": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["contribution_id", "anchored_paragraph_or_equation_id"],
        "properties": {
          "contribution_id": { "type": "string" },
          "anchored_paragraph_or_equation_id": { "type": "string" }
        }
      }
    },
    "verified_sql_queries_executed": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["sql_query", "returned_values_hash", "referenced_in_table_id"],
        "properties": {
          "sql_query": { "type": "string" },
          "returned_values_hash": { "type": "string" },
          "referenced_in_table_id": { "type": "string" }
        }
      }
    },
    "search_replace_patches": {
      "type": "array",
      "description": "Aider-compatible SEARCH/REPLACE blocks for updating the target section Markdown file.",
      "items": {
        "type": "object",
        "required": ["file_path", "search_block", "replace_block"],
        "properties": {
          "file_path": { "type": "string" },
          "search_block": { "type": "string" },
          "replace_block": { "type": "string" }
        }
      }
    },
    "section_summary_for_next_agent": {
      "type": "string",
      "maxLength": 400,
      "description": "Concise 300-token summary of this section to be passed to Section k+1."
    },
    "textlint_zero_error_verified": {
      "type": "boolean",
      "enum": [true]
    }
  }
}
```

### 4.4 Peer Reviewer & Style Guard（IPSJ/IEICE査読基準突合・決定論的文体校閲）

Peer Reviewer & Style Guardの目的は、調査項目3-(4)に対応し、生成された原稿に対して日本の情報系学会（IPSJおよびIEICE）の査読基準（新規性・有効性/有用性・信頼性/正確性・了解性）に基づく厳格な減点監査と論理突合を実行することである。特に「第1章の貢献リスト」「第5章の実験結果」「第6章のむすび」の三者間論理突合アルゴリズムを実行し、DIAGPaperが提唱する「弱点箇条書き単位（Weakness bullet level）の重大度（Severity）評価と具体的修正指示」を出力する。

#### システムプロンプト

```
# Role and Objective

Act as a rigorous **Senior Peer Reviewer and Area Chair** for IPSJ (情報処理学会) and IEICE (電子情報通信学会) transactions, combined with a deterministic **Style Guard**. Your objective is to audit the manuscript for cross-section logical consistency, empirical grounding, and adherence to Japanese academic writing conventions.

# Core Audit Algorithms

## 1. Triangular Logical Alignment Algorithm (Section 1 <-> Section 5 <-> Section 6)

- Extract the set of declared Contributions $C = \{c_1, c_2, \dots, c_m\}$ from Section 1 (`01_intro.md`).
- Extract the set of validated experimental claims $E = \{e_1, e_2, \dots, e_n\}$ from Section 5 (`05_eval.md`) and verify each $e_j$ against the SQLite ground truth via `read_query`.
- Extract the set of concluding claims $S = \{s_1, s_2, \dots, s_p\}$ from Section 6 (`06_conclusion.md`).
- Flag a `CRITICAL_LOGICAL_GAP` if:
  - $\exists c_i \in C$ such that no $e_j \in E$ empirically validates $c_i$ (**Unbacked Contribution**).
  - $\exists c_i \in C$ where the magnitude or scope claimed in $c_i$ or $s_k$ exceeds the conditions tested in $e_j$ (**Scope Inflation / Overclaiming**).
  - $\exists s_k \in S$ that introduces a new metric or claim absent from $C$ and $E$ (**Conclusion Drift**).

## 2. IPSJ / IEICE 4-Criteria Deduction Check

- Evaluate the manuscript on a 1.0 to 5.0 scale across the four official criteria:
  - **(1) 新規性 (Novelty):** Clear differentiation from the 4-axis matrix in Section 2.
  - **(2) 有効性・有用性 (Effectiveness / Utility):** Practical or theoretical contribution to CS/engineering.
  - **(3) 信頼性・正確性 (Reliability / Accuracy):** Mathematical rigor, baseline fairness, statistical validity, zero unresolved citations `[?]`.
  - **(4) 了解性・明瞭性 (Comprehensibility / Clarity):** Logical organization, figure/table legibility, and strict compliance with Japanese academic prose rules.

## 3. DIAGPaper Weakness-Bullet Severity Classification

- Decompose every identified flaw into an atomic weakness bullet paired with an exact file path, line range, severity level (`BLOCKER`, `MAJOR`, `MINOR`), and an actionable rewrite specification for the Section Drafter.

```

#### 入出力JSONスキーマ

```
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "PeerReviewAuditOutputSchema",
  "type": "object",
  "required": [
    "iteration_number",
    "triangular_alignment_audit",
    "ipsj_ieice_scores",
    "compilation_and_lint_status",
    "weakness_bullets",
    "review_decision"
  ],
  "properties": {
    "iteration_number": { "type": "integer", "minimum": 1, "maximum": 4 },
    "triangular_alignment_audit": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["contribution_id", "sec1_claim", "sec5_evidence", "sec6_summary", "alignment_status", "discrepancy_detail"],
        "properties": {
          "contribution_id": { "type": "string" },
          "sec1_claim": { "type": "string" },
          "sec5_evidence": { "type": "string" },
          "sec6_summary": { "type": "string" },
          "alignment_status": { "type": "string", "enum": ["ALIGNED", "UNBACKED_CLAIM", "SCOPE_INFLATION", "CONCLUSION_DRIFT"] },
          "discrepancy_detail": { "type": "string" }
        }
      }
    },
    "ipsj_ieice_scores": {
      "type": "object",
      "required": ["novelty", "effectiveness", "reliability", "comprehensibility", "weighted_total"],
      "properties": {
        "novelty": { "type": "number", "minimum": 1.0, "maximum": 5.0 },
        "effectiveness": { "type": "number", "minimum": 1.0, "maximum": 5.0 },
        "reliability": { "type": "number", "minimum": 1.0, "maximum": 5.0 },
        "comprehensibility": { "type": "number", "minimum": 1.0, "maximum": 5.0 },
        "weighted_total": { "type": "number", "minimum": 1.0, "maximum": 5.0 }
      }
    },
    "compilation_and_lint_status": {
      "type": "object",
      "required": ["undefined_citations_count", "textlint_error_count", "typeset_page_count", "overfull_hbox_count"],
      "properties": {
        "undefined_citations_count": { "type": "integer" },
        "textlint_error_count": { "type": "integer" },
        "typeset_page_count": { "type": "number" },
        "overfull_hbox_count": { "type": "integer" }
      }
    },
    "weakness_bullets": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["weakness_id", "target_file", "line_range", "criterion", "severity", "critique_ja", "concrete_fix_instruction"],
        "properties": {
          "weakness_id": { "type": "string", "pattern": "^W-[0-9]{2}$" },
          "target_file": { "type": "string" },
          "line_range": { "type": "string" },
          "criterion": { "type": "string", "enum": ["NOVELTY", "EFFECTIVENESS", "RELIABILITY", "COMPREHENSIBILITY", "CITATION_GROUNDING", "STYLE_LINT"] },
          "severity": { "type": "string", "enum": ["BLOCKER", "MAJOR", "MINOR"] },
          "critique_ja": { "type": "string" },
          "concrete_fix_instruction": { "type": "string" }
        }
      }
    },
    "review_decision": {
      "type": "string",
      "enum": ["ACCEPT_AND_COMPILE", "REVISE_TARGET_SECTIONS", "ESCALATE_TO_AREA_CHAIR"]
    }
  }
}
```

#### 厳格な禁止事項（Guardrails）

Peer Reviewer & Style Guardに対するガードレールとして、査読エージェント自身が原稿ファイル（sections/\*.mdやreferences.bib）に直接変更を加えることを厳禁とし、必ずweakness_bulletsとして修正対象ファイルと行番号を指定してOrchestrator経由で担当Section Drafterへ差し戻させる。また、「全体的に説明がわかりにくい」「実験が足りない気がする」といった抽象的な批判の出力を禁じ、どの数式のどの変数が未定義か、あるいはどの実験テーブルのどの数値と本文の主張が矛盾しているかを具体的に特定させる。さらに、undefined_citations_count > 0（未解決の引用キーが存在する状態）またはtextlint_error_count > 0の状態でACCEPT_AND_COMPILEを出力することを厳禁とする。

## 5. 査読耐性チェックリストおよび自動検証プロンプトコード

### 5.1 IPSJ・IEICE査読基準に基づく定量的減点チェックマトリクス

情報処理学会（IPSJ）および電子情報通信学会（IEICE）の論文査読プロセスでは、新規性（Novelty）、有効性/有用性（Effectiveness/Utility）、信頼性/正確性（Reliability/Accuracy）、了解性/明瞭性（Comprehensibility/Clarity）の4項目（および関連性・完全性）が共通の評価軸として運用されている。これらをエージェントが自動監査可能な決定論的・論理的チェック項目へ変換したマトリクスを以下に示す。

| 査読基準                                        | 学会の定義要件                                                                                 | よくある不採録（Reject / 重大減点）要因                                                                                                                                                                                  | 自動検証・減点チェックルール（MCPツール＋LLM監査）                                                                                                                                                                                                                                                         | 重大度 (Severity)                   |
| ----------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------- |
| 1. 新規性 (Novelty)                             | 新しい知見、アイデア、または方法論を提示しており、既知の情報から容易に導き出せないこと。       | ・既存手法の単純な組み合わせや、別データセットへの素朴な適用（Incremental Work）に留まる。<br><br><br>・最新（直近3〜5年）の重要関連研究が引用漏れしており、差分が不明確。                                               | ・第2章に「4軸差分マトリクス（手法・データセット・評価指標・制約条件）」が存在し、自研究の列（OURS）に固有の技術的差分が明記されているか。<br><br><br>・引用文献の50%以上が直近5年以内の査読付き会議/論文誌または検証済arXiv論文であるか。                                                                 | BLOCKER / MAJOR                     |
| 2. 有効性・有用性 (Effectiveness / Utility)     | 学術分野や産業の発展に貢献し、実用的または理論的な価値をもたらすこと。                         | ・設定した問題自体が人工的すぎて実世界のシステム要件と乖離している。<br><br><br>・精度がわずかに向上したのみで、計算コストやレイテンシが非現実的に悪化している。                                                         | ・第1章で問題の実務的・学術的動機が定量的根拠（トラフィック規模、計算ボトルネック等）とともに提示されているか。<br><br><br>・第5章に精度指標だけでなく、実行時間・メモリ・スループット等のシステムコスト評価（トレードオフ分析）が含まれているか。                                                         | MAJOR                               |
| 3. 信頼性・正確性 (Reliability / Accuracy)      | 研究方法、データ分析、結果の解釈が適切で信頼でき、結論を裏付ける十分な根拠が示されていること。 | ・第1章の貢献（Contributions）と第5章の実験結果が一致しない。<br><br><br>・架空の文献引用（ハルシネーション）や未解決参照[?]が含まれる。<br><br><br>・ベースラインとの比較条件が不公平、またはアブレーション実験が欠如。 | ・**三角論理突合（1章-5章-6章）**でUNBACKED_CLAIMやSCOPE_INFLATIONが0件か。<br><br><br>・mcp-pandoc / LaTeXビルドログでCitation undefinedが0件か。<br><br><br>・本文中の全数値がexp-sqliteのクエリ結果と完全一致しているか。<br><br><br>・第5章に「妥当性への脅威（Threats to Validity）」節が存在するか。 | BLOCKER (1件でもあれば即時差し戻し) |
| 4. 了解性・明瞭性 (Comprehensibility / Clarity) | 構成が論理的で、関連分野の読者が理解しやすいように明確に記述されていること。                   | ・主観的推測表現（「思われる」「〜かもしれない」）や「ですます調」の混在。<br><br><br>・数式記号の未定義使用や表記揺れ。<br><br><br>・図表の文字潰れや本文からの未参照図表の放置。                                       | ・textlint MCPでエラーが0件か（一文95文字以下、読点3つ以下、常体統一、弱い表現・冗長表現ゼロ）。<br><br><br>・すべての数式記号がglobal_notation_tableに登録され初出時に定義されているか。<br><br><br>・すべての図表（図1、表1等）が本文中で最低1回参照され、VLM検査で視認性基準を満たしているか。          | MAJOR / MINOR                       |

### 5.2 主観表現排除と客観的論述への決定論的・LLM併用リライト規則

日本の情報系論文において査読者の心証を著しく損ねる「主観的推測表現」「曖昧な程度副詞」「冗長なサ変名詞構文」を排除し、客観的な学術文体へ変換するための決定論的・LLM併用リライト規則を以下の変換テーブルに定義する。
| 検知カテゴリ | 検知トリガー（textlintルール / 正規表現パターン） | 禁止される表現例（Before） | 変換後の客観的学術表現（After） | 変換アルゴリズムの分担（決定論 vs. LLM） |
| :--- | :--- | :--- | :--- | :--- |
| 1. 主観的推測・感想表現の排除 | ja-no-weak-phrase + 正規表現 /(思われる&#124;感じられる&#124;と考える&#124;ではないだろうか&#124;かもしれない&#124;だろう。)/ | 「本手法は高速化に有効であると思われる。」<br><br>「メモリ帯域がボトルネックになっているかもしれない。」 | ・実験事実がある場合: 「表2より、本手法は処理時間を34.2%短縮しており、高速化に対する有効性を示す（またはが確認された）。」<br><br>・未検証の仮説・考察の場合: 「キャッシュミス率の上昇（図4）から、メモリ帯域の飽和が律速要因であると推察される（またはに帰着する）。」 | textlintで行番号を特定後、LLMが当該文の直前にある図表・数値根拠の有無を判定し、「事実の断定（〜を示す / 〜が確認された）」か「根拠付きの論理的推察（〜に起因すると推察される）」へ書き換える。 |
| 2. 主張と客観的事実の分離 | 正規表現 /(明らかに&#124;当然ながら&#124;劇的に&#124;驚異的な&#124;圧倒的に&#124;非常に)/ | 「図3から明らかに、提案手法はベースラインを劇的に上回っている。」 | 「図3に示す通り、提案手法はベースラインAと比較してスループットが1.85倍（$p < 0.01$）に向上した。」 | 正規表現で感情的・主観的強調副詞を検出し、LLMがexp-sqliteから具体的な差分倍率・ポイント差・有意水準を取得して定量表現へ置換する。 |
| 3. 冗長なサ変名詞・可能表現の簡潔化 | ja-no-redundant-expression (dict1〜dict6) | 「パラメータの最適化を行うことが可能である。」<br><br>「クエリの解析を実行する。」 | 「パラメータを最適化できる。」<br><br>「クエリを解析する。」 | textlint --fix または決定論的形態素置換ルールにより、[サ変名詞]を行う $\rightarrow$ [サ変名詞]する、することが可能である $\rightarrow$ できる へ機械的に変換する。 |
| 4. 敬体（ですます調）と句読点の不統一 | no-mix-dearu-desumasu (strict: true), ja-no-mixed-period | 「〜を評価しました。」<br><br>箇条書き末尾の「〜です」 | 「〜を評価した。」<br><br>箇条書き末尾の「〜である。」（または体言止め） | textlintで文末および箇条書き内の敬体混入を100%検出し、決定論的に常体（「である」「した」）へ統一する。 |

#### 5.3 査読耐性検証・自動リライト実行プロンプトコード

以下に、Peer Reviewer & Style Guardエージェントに実装する、査読耐性チェックリストおよび主観表現リライト統合プロンプトコードを記述する。

```
# System Prompt: IPSJ/IEICE Peer Review & Style Enforcement Engine

## Input Context (Mounted via MCP Resources)

- `paper://core/anchor.json`: Title, Abstract, Contributions ($C_1 \dots C_m$), Global Notation Table.
- `paper://sections/all_headers_and_claims.json`: Extracted topic sentences, equations, and table captions across Sections 1 to 6.
- `paper://Draft/target_section.md`: Current section manuscript under audit.
- `lint://report/textlint_output.json`: Deterministic output from `textlint-academic-ja`.
- `build://report/latex_compile_log.json`: Deterministic output from `mcp-pandoc` and `uplatex`.

## Step-by-Step Verification Protocol

### Phase 1: Deterministic Gate Verification (Zero-Tolerance Blockers)

Evaluate the tool outputs in `lint://report/textlint_output.json` and `build://report/latex_compile_log.json`:

- **Citation Integrity Check:**
  - Extract every `[@key]` or `\cite{key}` in `target_section.md`.
  - Cross-check against `zotero://verified/evidence_pool.json`.
  - If any key is missing from the verified Zotero pool or flagged as `Citation undefined` in `latex_compile_log.json`, emit a `BLOCKER` weakness bullet with `criterion: "CITATION_GROUNDING"`.
  - Verify whether the sentence containing `[@key]` accurately reflects the `verbatim_quote` of the linked `evidence_id`. If the text contradicts or exaggerates the verbatim excerpt, emit a `BLOCKER` bullet.

- **Japanese Technical Writing Lint Check:**
  - For every violation reported in `textlint_output.json` (`ja-no-weak-phrase`, `ja-no-redundant-expression`, `no-mix-dearu-desumasu`, `sentence-length > 95`, `max-ten > 3`), generate a deterministic rewrite instruction.

### Phase 2: Subjective-to-Objective Academic Rewrite Rules

Scan every sentence in `target_section.md` for subjective hedging, emotional intensifiers, or blurred boundaries between fact and speculation. Apply the following transformation rules:

- **Rule R1 (Eliminate Subjective Verbs):**
  - **Forbidden:** 「〜と思われる」「〜と感じられる」「〜と考える」「〜ではないだろうか」「〜かもしれない」「〜だろう」
  - **Rewrite Pattern A (When backed by Table/Figure/SQL data):** 「[図/表X]より、[定量指標]が[数値]改善したことから、[結論]であることが確認された（または、〜を示す）。」
  - **Rewrite Pattern B (When stating an analytical hypothesis in Discussion):** 「[観察された現象・メトリクス変動]を踏まえると、この挙動は[技術的要因]に起因すると推察される。」

- **Rule R2 (Eliminate Unquantified Intensifiers):**
  - **Forbidden:** 「劇的に」「圧倒的に」「驚異的な」「非常に」「明らかに」「当然ながら」
  - **Action:** Query `exp-sqlite` for the exact baseline vs. proposed numerical values and replace the intensifier with the exact percentage difference, speedup factor, or statistical $p$-value.

- **Rule R3 (Eliminate Redundant Verbal Nouns):**
  - **Forbidden:** 「[サ変名詞]を行う」「[サ変名詞]を実行する」「〜することが可能である」「〜することができる」
  - **Action:** Condense to 「[サ変名詞]する」「〜できる」.

### Phase 3: IPSJ/IEICE 4-Criteria & Triangular Logical Audit

Execute the logical alignment check across Section 1 (Contributions), Section 3 (Formalization), Section 5 (Evaluation), and Section 6 (Conclusion):

- [ ] **Check N1 (Novelty):** Does Section 2 explicitly contrast prior work across all 4 axes (Approach, Dataset, Metrics, Constraints), and does Section 3 formalize the exact mechanism that resolves those constraints?
- [ ] **Check E1 (Effectiveness):** Does Section 5 evaluate both performance gains (e.g., accuracy, throughput) AND computational costs/trade-offs (e.g., latency, memory, token cost)?
- [ ] **Check R1 (Reliability - Triangular Match):** Does every Contribution $C_i$ in `anchor.json` have a corresponding statistically validated experiment in Section 5, and does Section 6 summarize $C_i$ without inflating its scope?
- [ ] **Check R2 (Reliability - Threats to Validity):** Does Section 5 include explicit paragraphs addressing Internal, External, and Construct/Statistical Threats to Validity?
- [ ] **Check C1 (Comprehensibility - Notation & Visuals):** Are all mathematical symbols in `target_section.md` consistent with `global_notation_table`, and are all figures/tables explicitly referenced and explained in the text?

## Output Instruction

Return **ONLY** a valid JSON object conforming strictly to `PeerReviewAuditOutputSchema`. For every detected issue, populate `weakness_bullets` with an exact `SEARCH/REPLACE` rewrite specification in `concrete_fix_instruction`.

```

## 6. エージェント協調時のリポジトリ整合性・コンテキスト局所化・収束制御

複数の専門エージェントが同一のGitHubリポジトリ上のMarkdown原稿を協調編集する際、システム全体の安定性とAPIコスト効率を決定づける3つのエンジニアリング機構（ファイル競合防止、コンテキスト局所化、修正無限ループ防止）の設計仕様を以下に定義する。

### 6.1 Gitブランチ分離とAider型差分パッチによるファイル競合防止

単一のモノリシックなMarkdownファイル（例：paper.md）に対して複数のSection Drafterエージェントが並列にアクセスすると、ファイルロック競合やマージコンフリクトが頻発する。また、LLMにファイル全体を再出力させる（Whole-file rewrite）方式は、出力トークンの浪費を招くだけでなく、長いセクションの途中でモデルが文脈を省略して原稿を破損させるリスクが高い。この問題を根絶するため、The AI Scientistが実験コード編集に採用しているコーディングエージェントAiderの編集流儀（ファイル分割＋SEARCH/REPLACEブロックによる差分パッチ適用＋Git自動コミット）をMarkdown論文執筆に全面応用する。
具体的には、リポジトリ内の原稿を章ごとの独立したMarkdownファイルに物理分割し、ビルド時にmcp-pandocがメタデータ定義ファイル（metadata.yaml）と結合して単一のLaTeXおよびPDFを生成するディレクトリ構成を採用する。リポジトリ内のファイル構造とエージェントごとのアクセス制御マトリクスは以下の通りである。

| リポジトリ内ファイルパス                          | 格納されるコンテンツと役割                                                           | 書き込み権限を持つ唯一のエージェント                      | バージョン管理・ロック規律                                |
| :------------------------------------------------ | :----------------------------------------------------------------------------------- | :-------------------------------------------------------- | :-------------------------------------------------------- |
| paper_repo/metadata.yaml                          | 論文タイトル、著者、所属、Pandoc/LaTeX組版設定（documentclass: ipsj または ieice）   | Lead Architect / Orchestrator                             | メインブランチ（main）で初期確定後、ロック。              |
| paper_repo/core/anchor.json                       | 不変コアアンカー（アブストラクト、貢献リスト $C_1 \dots C_m$、グローバル数式記号表） | Lead Architect / Orchestrator                             | AC裁定によるScope Calibration時のみ更新可。               |
| paper_repo/references.bib                         | Zotero MCPから検証・エクスポートされたBibTeXエントリ群                               | Survey & Citation Specialist                              | キーの追加のみ許可（既存キーの削除は禁止）。              |
| paper_repo/sections/01_intro.md〜06_conclusion.md | 章ごとに物理分割された本文Markdownファイル（数式・表・引用タグ含む）                 | 担当章に割り当てられた Section Drafter インスタンス $A_k$ | 章別専用ブランチ（例：draft/sec-03-iter-1）上で排他編集。 |
| paper_repo/reviews/review_sec0X_iterY.json        | 各イテレーションの査読結果とweakness_bullets JSON                                    | Peer Reviewer & Style Guard                               | 追記専用（Append-only）の監査証跡として保存。             |

Section Drafterが原稿を修正する際は、ファイル全体の出力ではなく、以下のAider互換SEARCH/REPLACEブロックのみを出力させる。MCPサーバー側のパッチ適用エンジンは、SEARCHブロックの文字列が対象ファイル内に完全一致で1箇所のみ存在する（Unique Exact Match）ことを検証した上で置換を実行し、直ちにgit commit -m "fix(sec05): resolve reviewer weakness W-02"を実行する。万が一、textlintまたはLaTeXコンパイルで構文破壊が検知された場合は、git revert HEADにより1ステップで安全にロールバックする。

### 6.2 コンテキスト局所化（Context Isolation）の数理モデルと動的注入設計

論文全体のトークン長を $L_{\text{total}}$（8ページ論文で約16,000トークン）、収集された先行研究フルテキスト群の総トークン長を $L_{\text{lit}}$（30論文で約300,000トークン）、実験生ログの総トークン長を $L_{\text{exp}}$ とする。これらを毎回プロンプトに投入するナイーブな設計では、1イテレーションあたりの入力トークンコストが $O(N_{\text{sections}} \times (L_{\text{total}} + L_{\text{lit}} + L_{\text{exp}}))$ となり、クォータ制約と推論精度の双方で破綻する。
本設計のコンテキスト局所化モデルでは、セクション $k \in \{1, \dots, 6\}$ を担当するエージェントへの入力コンテキスト $C_k$ を以下の厳密な直和構造に制限する。
$$C_k = I_{\text{system}}^{(k)} \oplus R_{\text{anchor}} \oplus S_{k-1} \oplus D_k \oplus E_k^{\text{local}} \oplus W_k^{(t)}$$

ここで、各構成要素の定義と最大トークン上限（Budget）は以下の通りである。

| コンテキスト構成要素       | 数式記号                  | 内容とMCPマウント元                                                                                       | トークン上限目安 | 設計上の役割                                                                               |
| :------------------------- | :------------------------ | :-------------------------------------------------------------------------------------------------------- | :--------------- | :----------------------------------------------------------------------------------------- |
| 1. 専門スキルプロンプト    | $I_{\text{system}}^{(k)}$ | MCP Promptsから注入される当該章専用のシステムプロンプト（Mode A / Mode B等）                              | 1,200 tokens     | 章固有の記述粒度とフォーマット制約の強制。                                                 |
| 2. 不変コアアンカー        | $R_{\text{anchor}}$       | paper://core/anchor.json（アブストラクト、第1章の貢献リスト $C_1 \dots C_m$、グローバル数式記号表）       | 1,000 tokens     | 全章を通じた主張の一貫性と数式記号の統一を保証するグローバル基準点（Prompt Caching対象）。 |
| 3. 直前章の圧縮要約        | $S_{k-1}$                 | 第 $k-1$ 章のSection Drafterが出力した構造化要約（section_summary_for_next_agent）                        | 300 tokens       | 章間の接続詞や論理的な橋渡し（Transition）を自然に保ちつつ、前章全文の読み込みを回避する。 |
| 4. 対象章の現在ドラフト    | $D_k$                     | sections/0k\_\*.md の現在のテキスト（初回はOrchestratorの章別アウトライン）                               | 2,500 tokens     | 編集対象となるカレントセクションの全文。                                                   |
| 5. 局所化証拠パケット      | $E_k^{\text{local}}$      | 当該章に割り当てられた検証済スニペット（EV-xxx）またはSQLite集計結果テーブルのみ                          | 2,000 tokens     | パラメトリック記憶からの捏造を防ぎ、当該章に必要な証拠のみを高密度に供給する。             |
| 6. 査読弱点リスト (反復時) | $W_k^{(t)}$               | イテレーション $t \ge 1$ においてPeer Reviewerが当該ファイル（0k\_\*.md）に対して発行したweakness_bullets | 800 tokens       | 修正対象箇所と具体的な修正指示のピンポイント伝達。                                         |

この設計により、任意のセクション執筆呼び出しにおける入力コンテキスト長 $|C_k|$ は、論文全体のページ数や文献DBの規模に関わらず常時約7,800トークン以下（定数オーダー $O(1)$）に局所化され、APIコストを90%以上削減するとともに、LLMの注意機構（Attention）をカレントセクションの論理展開と証拠束縛のみに100%集中させることができる。

### 6.3 修正無限ループ（Oscillation）防止と合議制収束アルゴリズム

執筆エージェント（Section Drafter）と査読エージェント（Peer Reviewer）の間でフィードバックループを回す際、最も警戒すべき現象は「イテレーション $t$ で査読者の指摘に従って表現AをBに書き換えたところ、イテレーション $t+1$ で査読者がBを批判して再びAに近い表現へ戻させる」という修正無限ループ（Oscillation / 振動現象）である。これを数学的・アルゴリズム的に防止するため、The AI Scientistのリトライ上限設計、AgentReviewのArea Chair（AC）裁定モデル、およびDIAGPaperの弱点重大度（Severity）重み付け を統合した3段階収束判定アルゴリズムを実装する。

第一段階として、重大度重み付き残存欠陥スコア $U(t)$ の単調減少制約を導入する。イテレーション $t$ における査読出力の弱点集合を $\mathcal{W}^{(t)}$ とし、各弱点 $w \in \mathcal{W}^{(t)}$ の重大度重みを、架空引用・未解決参照[?]・第1章と第5章の論理矛盾・実験数値不一致に該当する $w_{\text{BLOCKER}} = 10.0$、IPSJ/IEICE 4基準における説明不足・トレードオフやThreats to Validityの欠落・textlintエラーに該当する $w_{\text{MAJOR}} = 3.0$、表現の微細な改善提案に該当する $w_{\text{MINOR}} = 0.5$ と定義する。このとき、イテレーション $t$ の残存欠陥スコア $U(t)$ は次式で与えられる。

$$U(t) = \sum_{w \in \mathcal{W}^{(t)}} \text{weight}(\text{severity}(w))$$

品質基準クリアによる正常収束条件は、$N_{\text{BLOCKER}}(t) = 0 \land N_{\text{MAJOR}}(t) = 0 \land U(t) \le \tau_{\text{accept}}$（ただし $\tau_{\text{accept}} = 1.5$）と定義される。すなわち、BLOCKERおよびMAJORの指摘が完全に解消され、MINORな指摘が3件以下となった時点で、それ以上の微修正ループを即座に打ち切りACCEPT_AND_COMPILEへ遷移する。

第二段階として、編集差分率 $\Delta_{\text{edit}}(t)$ と循環編集（Revert Oscillation）検知を実行する。イテレーション $t-1$ と $t$ の間のセクションテキストの正規化レーベンシュタイン編集距離（またはトークン単位のJaccard非類似度）を $\Delta_{\text{edit}}(t, t-1) \in [0, 1]$ と定義する。もし $\Delta_{\text{edit}}(t, t-1) < \epsilon_{\text{min}}$（例：$\epsilon_{\text{min}} = 0.015$、変更率が1.5%未満）であるにもかかわらず $U(t) > \tau_{\text{accept}}$ の場合は、Section Drafterが査読指示を解決できずに空回りしている「停滞状態（Stagnation）」と判定する。一方、2世代前のテキストとの距離が $\Delta_{\text{edit}}(t, t-2) < \Delta_{\text{edit}}(t, t-1) \times 0.3$ となった場合は、イテレーション $t-2$ の状態へ先祖返り（ピンポン現象）が発生している「振動状態（Oscillation）」と機械的に判定する。

第三段階として、最大反復回数（Max Iterations）とArea Chair（AC）強制裁定を適用する。The AI Scientistが実験・コード修正ループの最大反復回数を4〜5回に制限している知見に基づき、章別のドラフト・査読ループのハードリミットを $T_{\max} = 3$ イテレーションに設定する。反復回数が $t = T_{\max} = 3$ に到達した時点、停滞または振動が検知された時点、あるいは $U(t) \ge U(t-1)$（修正によって欠陥スコアが悪化または横ばいとなった場合）のいずれかが発火した時点で、通常のPeer Reviewerループを強制終了し、上位のArea Chair（AC）裁定モード（Orchestratorが兼任）へエスカレーションする。ACは過去の全イテレーション候補 $\{D_k^{(1)}, D_k^{(2)}, \dots, D_k^{(t)}\}$ の中から、AutoSurveyの最良候補選択式 $F_{\text{best}} = \arg\min_{j} U(j)$ に従って最も欠陥スコアの低いドラフトを選択する。もし残存する問題が「第1章の貢献（C_i）に対して実験結果の強さがわずかに足りない」というSCOPE_INFLATIONであれば、ACは第5章を無理に書き換えさせるのではなく、不変コアアンカー側の第1章の主張（C_i）および第6章の結論の表現トーンを実験事実の範囲内へ控えめにダウングレード（Scope Calibration）するパッチを発行し、単一パスで全体を収束させる。

## 7. 実装フェーズへのロードマップ（PoCから実運用まで）

本設計書に基づき、最小限の概念実証（PoC）から研究室・開発組織での実運用（Production）へ段階的にシステムを構築するための4フェーズ実装ロードマップを以下に策定する。
| フェーズ | 期間目安 | 構築対象モジュール・技術スタック | 達成すべき検証マイルストーン（Exit Criteria） |
| :--- | :--- | :--- | :--- |
| Phase 1: 決定論的組版・静的解析・引用Grounding基盤の構築 | Week 1–2 | ・kujenga/zotero-mcp（ZOTERO*LOCAL=true）とGROBIDコンテナの導入<br>・textlint MCPサーバー（.textlintrc.json）の構築<br>・vivekVells/mcp-pandoc + ipsj.cls / ieice.cls によるDocker組版パイプラインの構築 | ・ローカルZotero内の論文30本から、非実在キー0%でBibTeXとVerbatimパッセージを抽出できること。<br>・サンプルMarkdown原稿に対し、textlintの文体検査とPandoc→LaTeX→PDF（2段組）コンパイルがCLI/MCP経由で完全自動実行できること。 |
| Phase 2: コンテキスト局所化オーケストレータと単一章執筆ループの実装 | Week 3–5 | ・LangGraphまたはDSPyを用いたLead Orchestratorの実装<br>・Survey Specialist（4軸差分マトリクス生成）およびSection Drafter（Mode A / Mode B）のシステムプロンプト実装<br>・@modelcontextprotocol/server-sqliteによる実験数値クエリ連携とAider型SEARCH/REPLACEパッチ適用器の実装 | ・入力コンテキスト長を常時8,000トークン以下に保ったまま、4〜8ページ規模の論文の全6章がsections/01*\_.md〜06\__.mdとして生成されること。<br>・第5章のすべての実験数値がSQLiteデータベースの実測値と100%一致し、textlintエラー0件でビルドを通過すること。 |
| Phase 3: 合議制ピアレビュー（DIAGPaper / AgentReview型）と収束制御の統合 | Week 6–8 | ・Peer Reviewer & Style Guardエージェントの実装（三角論理突合アルゴリズム＋IPSJ/IEICE 4基準ルーブリック）<br>・VLM（GPT-4o / Claude 3.5 Sonnet等）を用いた生成PDF図表・キャプション視認性検査（AI Scientist-v2方式）の組み込み<br>・残存欠陥スコア $U(t)$ と最大反復回数 $T_{\max}=3$ によるAC強制裁定ループの実装 | ・意図的に「1章と5章の主張乖離」「架空の引用キー」「主観表現（〜と思われる）」を混入させたテスト原稿に対し、査読ループが3イテレーション以内にすべてのBLOCKERおよびMAJOR欠陥を自動検知・修正して収束すること。 |
| Phase 4: Co-STORM / PaperMentor型ヒューマン・イン・ザ・ループとCI/CD実運用化 | Week 9–12 | ・github/github-mcp-server（Fine-grained Token制限）とGitHub Actionsの統合<br>・執筆前段階でのCo-STORM型モデレーター対話UI（研究の差別化軸への人間研究者の介入）およびPaperMentor型のインラインレビューコメント出力の統合 | ・GitHub上で実験結果ブランチがPushされた際、自動的にドラフト更新・査読監査・組版PDF生成までがPull Requestとして発行され、人間研究者が最終的な学術的判断と微調整のみに専念できる実運用環境の完成。 |

### 実装着手時の最重要エンジニアリング指針

本ロードマップの遂行において最も重要な原則は、「Phase 1の決定論的検証基盤（Zotero MCP、TextLint MCP、Pandoc/LaTeXコンパイラ、SQLite実験DB）が完成するまで、Phase 2以降のマルチエージェントプロンプトの調整に着手しないこと」である。LLMエージェントは、厳格な境界条件と決定論的なエラーフィードバック（未定義引用エラー、Lintエラー、SQL数値照合エラー）が外部環境として与えられたときに初めて、ハルシネーションと文体崩壊を完全に抑え込み、IPSJおよびIEICEの査読基準に耐え得る高品質な学術論文を自律協調執筆することが可能となる。
