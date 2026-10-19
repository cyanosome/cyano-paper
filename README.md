# 研究論文執筆プロジェクト：reserach_course_navi

本リポジトリは，情報処理学会（IPSJ）DBS/IFAT合同研究会（最大6ページ，締切 2026年11月13日）への論文投稿を目的とし，Obsidian配下でマルチエージェント（Antigravity）と人間が協調して執筆・ビルドを行うための統合環境です．

---

## 1. プロジェクト基本要件

* **対象研究会：** 第184回 データベースシステム研究会（SIG-DBS） / 第165回 情報基礎とアクセス技術研究会（SIG-IFAT） 合同研究会
* **開催日：** 2026年12月18日(金) 〜 19日(土)
* **原稿締切：** **2026年11月13日(金) 23:59（厳守）**
* **ページ制限：** **6ページ以内（推奨 5.5ページ前後）**
* **成果物形式：** 学会指定Word（`.docx`）形式（Pandoc自動生成）
* **リモートリポジトリ：** `https://github.com/cyanosome/reserch_course_navi`

---

## 2. ディレクトリ構成

```text
reserach_course_navi/
├── .gitignore                      # Git除外設定（dist/、キャッシュ等）
├── README.md                       # 本ドキュメント
├── build.ps1                       # Windowsローカル用 Pandoc ビルドスクリプト
├── build.sh                        # Linux/CI用 Pandoc ビルドスクリプト
│
├── .github/workflows/
│   └── build-paper.yml             # GitHub Actions CI（プッシュ時にWord自動生成）
│
├── .antigravity/skills/            # エージェント執筆・協調規律
│   ├── academic-style.md           # 学術文体（である調・客観表現・「提案手法」統一）
│   ├── pandoc-rules.md             # 相互参照記法（@fig, @tbl, @eq, [@cite]）
│   └── agent-coordination.md       # 排他制御（Task Board）・局所化コンテキスト
│
├── config/
│   ├── target_conf.yaml            # ターゲット学会制約（IPSJ 6P・他学会切り替え設定）
│   └── crossref_config.yaml        # pandoc-crossref 日本語化設定
│
├── context/
│   ├── research_context.md         # 単一真実源（研究概要・3大貢献・用語統一集）
│   └── task_board.md               # 執筆カンバン・章排他制御ボード
│
├── src/                            # 章別ソースMarkdown（全6章＋要旨）
│   ├── 00_abstract.md              # アブストラクト（目標0.5P）
│   ├── 01_introduction.md          # 第1章：はじめに（目標1.0P）
│   ├── 02_related_work.md          # 第2章：関連研究（目標0.8P）
│   ├── 03_proposed_method.md       # 第3章：提案手法（目標1.5P・コア）
│   ├── 04_implementation.md        # 第4章：実装（目標0.7P）
│   ├── 05_evaluation.md            # 第5章：実験と考察（目標1.5P・ダミーデータ駆動）
│   └── 06_conclusion.md            # 第6章：おわりに（目標0.5P）
│
├── assets/                         # 図表画像ディレクトリ（.gitkeep）
├── bib/
│   ├── references.bib              # BibTeX データベース
│   ├── ipsj.csl                    # 情報処理学会用 引用スタイル
│   └── ieice.csl                   # 電子情報通信学会用 引用スタイル（他学会用）
│
└── templates/
    ├── sig-ms2023.dot              # 学会公式Wordテンプレート（原本）
    ├── ipsj_sig.docx               # Pandoc用 Reference Docx（Word変換済）
    └── convert_dot_to_docx.ps1     # テンプレート変換スクリプト
```

---

## 3. 執筆戦略とエージェント協調規律

### 3.1 Inside-Out執筆順序
1. **第3章（提案手法）＆ 第4章（実装）：** 最も具体物があるコアを固定し、開発スコープを画定。
2. **第5章（実験と考察）：** ダミー図表を先行配置し、検証できたこと／限界の境界線を確定。
3. **第2章（関連研究）：** 提案手法の差分に基づき、既存研究とのポジショニングを明確化。
4. **第1章（はじめに）：** 実証された貢献（3点）のみを宣言。
5. **第6章（おわりに）：** 1章の問いに答え、5章の限界を今後の課題へ昇華。
6. **要旨・推敲：** 全体の最終照合。

### 3.2 排他制御プロトコル
複数エージェントが作業する際は、`context/task_board.md` で対象章のステータスを `In Progress` に設定し、他エージェントとの重複編集を禁止します。

### 3.3 記法規律
* **図の参照：** `![説明](assets/fig.png){#fig:label}` $\to$ 本文中 `@fig:label`
* **表の参照：** `Table: 説明 {#tbl:label}` $\to$ 本文中 `@tbl:label`
* **式の参照：** `$$ 式 $${#eq:label}` $\to$ 本文中 `@eq:label`
* **文献引用：** `[@key]` または `[@key1; @key2]`

---

## 4. ビルド方法

### 方法A: GitHub Actions CI（推奨・環境依存なし）
本リポジトリに `git push` すると、GitHub Actions が自動起動して Ubuntu 上で Pandoc + pandoc-crossref を実行し、Word原稿を生成します。
* **成果物の取得方法：**
  1. GitHubリポジトリの **「Actions」** タブを開く。
  2. 実行されたワークフロー（`Build Paper Draft (.docx)`）をクリック。
  3. 最下部の **「Artifacts」** から `paper_draft_docx` をダウンロード（Wordファイルが同梱されています）。

### 方法B: Windowsローカルでのビルド
ローカルマシンに Pandoc がインストールされている場合、以下のPowerShellスクリプトで即座にビルドできます：
```powershell
.\build.ps1
```
※Pandoc が未インストールの場合は `winget install JohnMacFarlane.Pandoc` で導入可能です。成果物は `dist/paper_draft.docx` に出力されます。

---

## 5. GitHub への手動プッシュ手順

本環境を GitHub（`https://github.com/cyanosome/reserch_course_navi`）へ初回プッシュする際は、本フォルダ（`reserach_course_navi`）内で以下のコマンドを実行してください。

### PowerShell での実行手順

```powershell
# 1. 必要に応じて Git のパスを通す（git コマンドが認識されない場合）
$env:Path = "C:\Users\1gk3269y\AppData\Local\Programs\Git\cmd;" + $env:Path

# 2. Git リポジトリの初期化
git init

# 3. リモートリポジトリの登録
git remote add origin https://github.com/cyanosome/reserch_course_navi.git

# 4. 全ファイルをステージング（.gitignore が効くため不要ファイルは除外されます）
git add .

# 5. 初回コミット
git commit -m "Initial commit: Setup multi-agent paper writing environment for IPSJ DBS/IFAT"

# 6. main ブランチの明示と push
git branch -M main
git push -u origin main
```
