# [ADR-0003] GitHub Actions CI環境におけるUbuntu 24.04およびツールバージョンの明示的固定

- **ステータス**: 承認済 (Accepted)
- **起票日**: 2026-10-23
- **決定者**: cyanosome
- **関連リンク**: [build-paper.yml](../../.github/workflows/build-paper.yml), [architecture.md](../architecture.md)

---

## 1. 背景と課題 (Context & Problem Statement)

論文原稿の自動ビルドを GitHub Actions で運用するにあたり、以下の問題に直面した：

1. `ubuntu-latest` をランナーに指定していると、GitHub側の環境更新に伴い Node ランタイムや依存パッケージの非互換（Node 20非推奨警告やライブラリの breaking change）によって突然CIが停止するリスクがある。
2. Pandoc や `pandoc-crossref` はバージョン間の依存が極めて厳密であり、Pandoc のバージョンと `pandoc-crossref` の対応バージョンが一致しないとバイナリが実行エラーを起こす。
3. 日本語学術論文の生成には、IPAフォント等の日本語フォントがCI環境内に適切に配置されている必要がある。

## 2. 決定の判断基準 (Decision Drivers)

- **ビルド再現性・堅牢性**: 締切直前（2026年11月13日）にCI環境の予期せぬアップデートでビルドが壊れる事態を100%防止すること。
- **バージョン整合性**: Pandoc と pandoc-crossref のバイナリ互換性を確実に維持すること。
- **ポータビリティ**: ローカル環境（Windows等）で pandoc-crossref が未導入であっても、GitHub Actions 経由で確実に最新の Word 原稿を入手できること。

## 3. 検討した選択肢 (Considered Options)

1. **選択肢 A: Ubuntu 24.04 + バージョン明示指定の Pandoc/pandoc-crossref + Node 24 対応 Actions (採用案)**
   - ランナーを `ubuntu-24.04` に明示固定。
   - Pandoc `3.1.11.1`、pandoc-crossref `v0.3.17.1` をdeb/tarアーカイブから直接インストール。
   - `actions/checkout@v7`, `actions/upload-artifact@v7` など最新アクションを採用。
2. **選択肢 B: `ubuntu-latest` + `apt-get install pandoc` (OS標準パッケージ)**
   - OSの最新イメージとディストリビューション標準のPandocパッケージを利用。
3. **選択肢 C: Docker コンテナイメージ（自作コンテナ）の利用**
   - Pandoc環境を事前ビルドした Docker イメージを用意して実行。

## 4. 決定事項と選定理由 (Decision & Rationale)

**採用**: **選択肢 A (Ubuntu 24.04 + バージョン明示指定)**

### 選定理由

- `ubuntu-24.04` に固定することで、将来的なランナー更新による予期せぬ不具合を排除できる。
- apt-getで提供されるPandocはバージョンが古く、`pandoc-crossref` の最新機能と整合しない場合がある。リリースバイナリ（Pandoc 3.1.11.1 + pandoc-crossref v0.3.17.1）を直接ダウンロードして配置することで、相互参照の安定性を完全に保証できる。
- 自作Dockerイメージの維持管理コストをかけずに、数行のシェルステップで高速に環境を立ち上げられる。

## 5. 各選択肢の評価 (Pros & Cons)

### 選択肢 A: [採用案] Ubuntu 24.04 + バージョン固定

- **メリット (+)**:
  - ビルドが極めて安定的。将来のBreaking changeを受けない。
  - アクションランタイム警告（Node 20等）が解消され、CIログがクリーンに保たれる。
- **デメリット・受容するリスク (-)**:
  - 将来ツールバージョンをアップデートしたい場合はワークフローファイルを明示的に更新する必要がある。

### 選択肢 B: [見送り案] ubuntu-latest + apt-get

- **デメリット・見送り理由 (-)**:
  - パッケージのバージョン不整合で `pandoc-crossref` が動作しないリスクが極めて高い。

### 選択肢 C: [見送り案] Docker コンテナ利用

- **デメリット・見送り理由 (-)**:
  - レジストリ管理やイメージのビルドキャッシュなど、本プロジェクトの規模に対して運用コストが過大。

## 6. 影響と結果 (Consequences)

- **良い影響 (Positive)**:
  - Gitリポジトリへ `push` するだけで、30〜45秒以内に完全な日本語Word原稿が Artifacts に生成される。
  - 執筆者がローカルのツールセットアップに手こずった場合でも、Webブラウザから最新原稿をダウンロードして確認可能。
- **次のアクション (Next Actions)**:
  - `.github/workflows/build-paper.yml` を標準ビルド定義として維持する。
