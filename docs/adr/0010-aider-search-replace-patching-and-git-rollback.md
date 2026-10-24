# [ADR-0010] Aider互換SEARCH/REPLACE差分パッチ編集とGit自動ロールバック機構の採用

- **ステータス**: 提案中 (Proposed)
- **起票日**: 2026-10-24
- **決定者 / 起票者**: cyanosome
- **関連リンク**: [architecture.md](../architecture.md), [調査レポート](../reports/autonomous_writing_architecture_report.md), [task_board.md](../../context/task_board.md), [adr/0005-4-agent-architecture-and-mcp-infrastructure.md](0005-4-agent-architecture-and-mcp-infrastructure.md)

---

## 1. 背景と課題 (Context & Problem Statement)

AIエージェントが既存のMarkdown原稿ファイルを加筆・推敲する際、最も原始的なアプローチは「ファイル全体の再生成（Whole-file rewrite）」である。しかし、学術論文の長文編集においてこの方式は以下の致命的な問題を引き起こす：

1. **コンテキスト省略による原稿破壊（Truncation Hazard）**:
   - 2,000〜3,000文字の長文章において、LLMが出力の途中で `// ... 既存の記述 ...` や `<!-- 中略 -->` と省略してしまい、重要な本文や数式・図表定義が消失する事故が頻発する。
2. **出力トークンの極端な浪費**:
   - わずか1〜2文の誤字や表現を直すためだけに、章全体の数千トークンを毎回出力させることになり、APIクォータとレイテンシを無駄に浪費する。
3. **安全な自動復元手段の欠如**:
   - 修正によってMarkdownの構文やLaTeX数式が壊れた場合、直前の正常な状態へ自動的・瞬時にロールバックする仕組みがない。

## 2. 決定の判断基準 (Decision Drivers)

- **編集の原子性と安全性 (Atomicity & Safety)**: 原稿の未変更部分を1文字も破壊せず、対象箇所のみをピンポイントで置換できること。
- **出力トークン効率の極大化**: 変更差分のみを出力させ、APIコストとレイテンシを最小化すること。
- **決定論的な即時ロールバック性**: ビルドやリントでエラーが検知された場合、1手で確実に直前の状態へ戻せること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: ファイル全体再生成（Whole-file Rewrite）（現状維持）**
   - 修正のたびにファイル全体を出力・上書きする。
2. **選択肢 B: 行番号指定による置換（Line-based Replacement）**
   - 「45行目から50行目を以下のテキストに置換」と指定する。
3. **選択肢 C: Aider互換 SEARCH/REPLACE 差分パッチ ＋ Git自動コミット/ロールバック (提案案)**
   - 変更前の文字列と変更後の文字列をブロックで出力させ、対象ファイル内で一意に完全一致（Unique Exact Match）することを検証して適用する。適用直後に自動コミットし、破壊時は `git revert` で復元する。

## 4. 決定事項と選定理由 (Decision & Rationale)

**提案**: **選択肢 C (Aider互換 SEARCH/REPLACE 差分パッチ ＋ Git自動ロールバック)**

### 選定理由

- コーディングエージェント Aider や The AI Scientist が実証している通り、`SEARCH/REPLACE` ブロック形式はLLMが最もミスを起こしにくく、省略事故を100%防止できる。
- 選択肢B（行番号指定）は、先行する修正によって行番号がズレると後続の修正が破綻する致命的欠陥があるが、SEARCH/REPLACEは文字列一致ベースであるため行ズレに強い。
- 置換実行直後にGit自動コミットを行うことで、万が一構文破壊が発生しても `git revert HEAD`（または `git checkout`）により決定論的かつ安全に即時復元できる。

---

## 5. 詳細仕様

### 5.1 Aider互換パッチフォーマット
Section Drafterエージェントは、原稿の修正指示を受けた際、ファイル全体ではなく以下のブロック形式のみを出力する：

```text
path/to/section_file.md
<<<<<<< SEARCH
修正対象となる既存のテキスト（完全一致）
=======
修正後の新しいテキスト
>>>>>>> REPLACE
```

### 5.2 適用前の一意完全一致検証（Unique Exact Match Rule）
パッチ適用エンジン（またはMCPツール）は、置換を実行する前に以下を検証する：
1. `SEARCH` ブロック内の文字列が、対象ファイル内に**正確に1箇所のみ存在する**こと（0箇所または2箇所以上ある場合は適用を即座に拒否し、エージェントへ文脈付きで再出力を要求）。
2. 置換実行後、直ちに `git commit -m "fix(sec0X): resolve weakness W-YY"` を実行して履歴を確定。

### 5.3 自動検査とロールバックプロトコル
コミット直後に決定論的ゲート検査を実行する：
1. `audit_paper.ps1`（未定義ラベル・引用キー検査）
2. `textlint`（構文・文体検査）
3. `build.ps1`（Pandoc組版テスト）

いずれかの検査が異常終了（Exit Code != 0）した場合、パッチ適用エンジンは直ちに以下を実行して安全に元の状態へ戻す：
```bash
git revert HEAD --no-edit
```

---

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - 長文原稿の加筆・修正時における「文脈の省略事故（コードやテキストの蒸発）」がゼロになる。
  - 出力トークン数が数千から数十〜数百トークンへ削減され、修正の往復時間が大幅に短縮される。
  - 構文破壊が発生しても安全に自動ロールバックされるため、自律修正ループが安心して実行できる。
- **留意点・トレードオフ (Negative / Neutral)**:
  - LLMが `SEARCH` ブロックを微妙に間違えた（空白や改行の不一致）場合、パッチ適用が拒否されるため、厳密な一致プロンプトの設計が必要。
- **次のアクション (Next Actions)**:
  - PythonまたはMCPツールによる Aider型 SEARCH/REPLACE パッチャーの実装（`scripts/apply_patch.py` 等）。
  - エージェントスキル（`agent-coordination.md`）への差分出力ルールの組み込み。

---

## 7. 参考資料 (References)

- [`autonomous_writing_architecture_report.md`](../reports/autonomous_writing_architecture_report.md): 第6.1節（Gitブランチ分離とAider型差分パッチによるファイル競合防止）
- Aider: AI Pair Programming in Your Terminal (Git-based diff protocol)
- Sakana AI: The AI Scientist-v2 Implementation Strategy
