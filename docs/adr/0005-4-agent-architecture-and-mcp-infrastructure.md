# [ADR-0005] 4-Agent役割分離アーキテクチャおよびTraefik/DockerによるMCPインフラ導入方針の採用

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-24
- **決定者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [調査レポート](../reports/autonomous_writing_architecture_report.md), [task_board.md](../../context/task_board.md), [governance.md](../governance.md)

---

## 1. 背景と課題 (Context & Problem Statement)

学術論文（特に情報処理学会 IPSJ / 電子情報通信学会 IEICE の査読付き論文および研究会技術報告 4〜8ページ）を自律協調執筆するにあたり、単一の汎用プロンプトや全エージェント一括権限によるシステム構築には以下の致命的な構造的課題が存在した：

1. **コンテキストウィンドウの枯渇と論理乖離 (Context Drift)**:
   - 全文原稿、文献チャンク、実験ログを全エージェントのプロンプトに常時投入すると、注意機構が分散し、第1章の貢献（Contributions）と第5章の実験、第6章の結言が章間で乖離する。
2. **役割逸脱による競合破壊 (Tool-Calling Hallucination)**:
   - 査読エージェント（Reviewer）にファイル書き込み権限を与えると、査読指摘を出す代わりに本文を勝手に直接編集して執筆者と競合を起こす。
   - 執筆エージェント（Drafter）にWeb検索権限を与えると、サーベイ担当が検証していない未承認文献を直接本文に混入させる。
3. **多言語・多ランタイムMCP群のインフラ統合の摩擦**:
   - 引用検証（Python `zotero-mcp`）、構文解析（Node.js `textlint`）、実験集計（Python/SQLite）、組版（Pandoc / TeX Live）、外部PDF構造解析（Java/C++ `GROBID`）など、依存ランタイムが多岐にわたり、ホストOS（Windows）への直入れは環境汚染とバージョン衝突を招く。

## 2. 決定の判断基準 (Decision Drivers)

- **関心の分離と最小権限の原則 (Least Privilege)**: エージェントの責務を認知フェーズごとに特化させ、権限外のツール呼出を物理遮断すること。
- **決定論的引用束縛 (Deterministic Citation Grounding)**: 非実在文献の引用率を0%に抑え込み、実測数値の完全一致を保証すること。
- **コンテキスト効率 ($O(1)$ 局所化)**: 入力トークン長を常時約7,800トークン以下に抑制し、APIコスト削減と指示追従性を最大化すること。
- **インフラの保守性・可搬性・観測性**: 多言語MCPツール群を疎結合に保ち、個別の更新や稼働状況のモニタリング（アクセスログ・レイテンシ）を容易にすること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: 単一エージェント ＋ ホスト直入れスクリプト（現状維持）**
   - 単一のAIアシスタントがPowerShell/Pythonスクリプトを直接叩いて章別執筆を進める。
2. **選択肢 B: 4-Agent分離 ＋ 単一巨大コンテナ内 STDIO 通信 (Fat Container)**
   - 全ツール（Node, Python, TeX, Java）を1つの巨大Dockerイメージ（5〜10GB）に詰め込み、`docker exec -i` の標準入出力（STDIO）パイプでやり取りする。
3. **選択肢 C: 4-Agent専門分離 ＋ Docker Compose & Traefik による HTTP/SSE MCPゲートウェイ (採用案)**
   - 4つの専門エージェントに責務を分離し、各MCPサーバーを独立した軽量コンテナとして常駐させ、リバースプロキシ Traefik により `/mcp/*` の単一Ingress・SSEストリーミングルーティング・RBACネットワーク遮断を行う。

## 4. 決定事項と選定理由 (Decision & Rationale)

**採用**: **選択肢 C (4-Agent専門分離 ＋ Docker Compose & Traefik MCPゲートウェイ)**

### 選定理由

#### 1. 4-Agent専門認知分離の採用
調査レポート [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md) の知見（PaperMentor, DIAGPaper, LIBRARIAN）に基づき、エージェントを以下の4つの専門役割に完全分離する：
- **① Lead Architect / Orchestrator**: 全体骨子、不変コアアンカー（`anchor.json`）、双方向トレースグラフ管理、Area Chair（AC）強制裁定。
- **② Survey & Citation Specialist**: Zotero/arXiv連携、LIBRARIAN型改変なし文識別子（`evidence_id`）抽出、4軸差分マトリクス生成、第2章執筆。
- **③ Section Drafter**:
  - *Mode A (第3・4章)*: グローバル記号表準拠、数理モデルと具体的実装の2層分離。
  - *Mode B (第5章)*: 実験DB数値直結、義務的考察4部構成（妥当性への脅威を含む）。
- **④ Peer Reviewer & Style Guard**: 三角論理突合（1章 ↔ 5章 ↔ 6章）、4大査読基準減点監査、DIAGPaper流の重大度（BLOCKER/MAJOR/MINOR）付き弱点差戻し（原稿編集権限は剥奪）。

#### 2. Traefik ＋ Docker Compose MCPインフラの採用
- **単一エンドポイント化**: クライアント（エージェント）側には `http://localhost/mcp/<service>` の単一URLのみを提供し、ポート番号の乱立を解消する。
- **Docker Label駆動のサービスディスカバリ**: `docker-compose.yml` にラベルを書くだけでTraefikが自動でルーティングテーブルを更新し、コンテナの追加・保守が極めて容易。
- **ネットワークレベルでのRBAC**: Traefikのミドルウェア（パス制限・ヘッダー認証・レートリミット）を挟むことで、DrafterやReviewerの役割逸脱（未検証文献検索や本文直接改変）をネットワーク層で物理遮断する。
- **STDIO資産のSSE化**: STDIO専用のOSS MCPサーバーには、コンテナ内で軽量な `supergateway` を前置してHTTP/SSE公開し、Traefikでストリーミング（バッファリング無効化）を通過させる。

---

## 5. エージェント別 最小権限アクセス制御 (RBAC Matrix)

| エージェント | 担当フェーズ | 許可されるMCPエンドポイント | 権限レベル | 遮断される操作と理由 |
| :--- | :--- | :--- | :---: | :--- |
| **Lead Architect** | 全体統括 | `/mcp/git/outline`<br>`/mcp/pandoc/full`<br>`/mcp/zotero/meta` | フル / 一部読取 | セクション本文の直接執筆は行わない（骨子・アンカー・マージ制御に特化）。 |
| **Survey Specialist** | 文献サーベイ | `/mcp/zotero/*`<br>`/mcp/arxiv/*` | **フルアクセス** | 実験DBクエリや本文第3〜6章の編集を遮断（文献収集と2章執筆に集中）。 |
| **Section Drafter** | 本文執筆 | `/mcp/sqlite/query`<br>`/mcp/textlint/*`<br>`/mcp/git/section` | **担当章のみ書込** | 未検証文献の外部直接検索を遮断（未承認引用の混入防止）。 |
| **Peer Reviewer** | 査読・校閲 | `/mcp/textlint/audit`<br>`/mcp/pandoc/check`<br>`/mcp/sqlite/verify` | **完全読取専用**<br>(reviews/ のみ書込) | **原稿ファイルへの直接書き込みを物理遮断**（勝手な修正を防ぎ差戻しを徹底）。 |

---

## 6. 各選択肢の評価 (Pros & Cons)

### 選択肢 C: [採用案] 4-Agent分離 ＋ Traefik / Compose MCP

- **メリット (+)**:
  - エージェントの責務が局所化され、入力トークンが定数オーダー（常時8,000tok以下）に抑えられる。
  - 各MCPツールが独立コンテナとして隔離され、イメージサイズが小さく障害が他に波及しない。
  - Traefikダッシュボード（`localhost:8080`）により、エージェントがどのツールを呼んだかが完全に可視化・監査できる。
  - エージェント暴走時のレートリミット（429遮断）が可能。
- **デメリット・受容するリスク (-)**:
  - Compose環境（WSL2 / Docker Desktop）の常駐リソース（メモリ2〜3GB程度）が必要。
  - STDIO専用MCPサーバーに対して `supergateway` によるSSE変換レイヤーを挟む構成管理が必要。

### 選択肢 A: [見送り案] 単一エージェント ＋ ホスト直入れ

- **デメリット・見送り理由 (-)**:
  - Node, Python, TeX, Javaの混在でWindows環境が汚染され、エージェントが容易にコンテキスト爆発や引用捏造を起こす。

### 選択肢 B: [見送り案] 単一巨大コンテナ ＋ STDIO

- **デメリット・見送り理由 (-)**:
  - 1つのDockerfileが肥大化し（ビルド時間増大・キャッシュ無効化頻発）、ツールの個別保守や障害切り分けが困難。

---

## 7. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - `docs/architecture.md` に記載された完成形態のシステム設計が、TraefikとDocker Composeの実装としてそのまま具現化される。
  - 論文執筆における「引用ハルシネーション0%」「章間論理乖離の機械的検知」「文体エラーゼロ」を再現性高く達成できる。
- **留意点・トレードオフ (Negative / Neutral)**:
  - 原稿ファイル（`src/`）を複数コンテナ間で共有するための共通バインドマウント設定が必要。
  - SSE通信のリアルタイム性を担保するため、Traefikのバッファリング設定を明示的に無効化する必要がある。
- **次のアクション (Next Actions)**:
  - `infra/docker-compose.yml` および Traefik設定ファイル群の初期構成の作成。
  - 各MCPサーバー用コンテナ（`textlint-mcp`, `sqlite-mcp` 等）のDockerfile作成。
  - `.antigravity/skills/` 配下のエージェントプロンプトを本ADRの役割分担に整合させる。

---

## 8. 参考資料 (References)

- [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md): 第3章（MCP基盤設計）、第4章（専門エージェント別プロンプト設計書）
- Model Context Protocol (MCP) Specification (Anthropic, 2024)
- Traefik v3 Documentation: Docker Provider, Routing, Server-Sent Events (SSE)
- PaperMentor: Specialized Skills & Role-Model Grounding (arXiv:2606.08857)
- DIAGPaper: Dynamic Review & Weakness-Bullet Severity Classification (arXiv:2601.07611)
