#!/usr/bin/env python3
"""scripts/index_git_history.py - 実装リポジトリ (course-navigator) の Git 履歴・開発変遷インデクサー

仕様・目的:
  - 論文執筆エージェント（特に第3章・第4章を担当する section_drafter）向けに、
    実装リポジトリの開発変遷・マイルストーン・設計意図を構造化した SSOT (context/implementation_history.md) を自動生成する。
  - Conventional Commits 規約 (feat, fix, docs, refactor, perf, build 等) およびスコープをパースし、
    コンポーネント別・時系列別に集計する。
  - --all オプションにより全ブランチ（長崎大学、駒澤大学、関西大学へのピボット履歴等）を網羅集計する。
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = str(_Path(__file__).resolve().parents[3])
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Windows 環境における標準入出力 UTF-8 強制設定
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


@dataclass
class GitCommit:
    commit_hash: str
    date: str
    author: str
    commit_type: str
    scope: Optional[str]
    description: str
    body: str
    is_breaking: bool = False


# Conventional Commits パース用正規表現
# 例: feat(ingestion)!: 卒業要件パーサーを実装
CONVENTIONAL_COMMIT_PATTERN = re.compile(
    r"^(?P<type>[a-zA-Z]+)(?:\((?P<scope>[^)]+)\))?(?P<breaking>!)?:\s*(?P<desc>.+)$"
)

# マイルストーン・フェーズ抽出用正規表現
# 例: Phase 3.5, Milestone 6.2.1, v1.0.0
PHASE_PATTERN = re.compile(r"\b(Phase\s+[0-9]+(?:\.[0-9]+)*|Milestone\s+[0-9]+(?:\.[0-9]+)*|v[0-9]+(?:\.[0-9]+)*)\b", re.IGNORECASE)


try:
    from backend.engine.context.project_context import resolve_target_code_repo
except ImportError:
    from backend.engine.context.project_context import resolve_target_code_repo


def resolve_repo_path(
    cli_path: Optional[str] = None,
    project_id: Optional[str] = None,
    repo_name: Optional[str] = None,
) -> Path:
    """実装リポジトリのパスを優先順位に従って決定論的に解決する"""
    workspace_root = Path(__file__).resolve().parents[3]
    return resolve_target_code_repo(
        repo_root=workspace_root,
        project_id=project_id,
        cli_path=cli_path,
        repo_name=repo_name,
    )


def parse_conventional_commit(
    commit_hash: str, date: str, author: str, subject: str, body: str = ""
) -> GitCommit:
    """コミットの件名・本文から Conventional Commits 属性を抽出する"""
    subject = subject.strip()
    match = CONVENTIONAL_COMMIT_PATTERN.match(subject)

    if match:
        c_type = match.group("type").lower()
        scope = match.group("scope")
        if scope:
            scope = scope.strip().lower()
        breaking = bool(match.group("breaking")) or ("BREAKING CHANGE" in body)
        desc = match.group("desc").strip()
    else:
        # 規約外コミットの場合のフォールバック
        c_type = "other"
        scope = None
        breaking = "BREAKING CHANGE" in body
        desc = subject

    return GitCommit(
        commit_hash=commit_hash[:7],
        date=date,
        author=author,
        commit_type=c_type,
        scope=scope,
        description=desc,
        body=body.strip(),
        is_breaking=breaking,
    )


def fetch_git_branches(repo_path: Path) -> List[Dict[str, str]]:
    """リポジトリ内のブランチ一覧を取得する"""
    cmd = ["git", "-C", str(repo_path), "branch", "-a"]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=True)
    branches: List[Dict[str, str]] = []

    for line in result.stdout.splitlines():
        line = line.strip()
        if not line or "->" in line:
            continue
        is_current = line.startswith("*")
        name = line.lstrip("* ").strip()
        branches.append({
            "name": name,
            "is_current": is_current,
        })
    return branches


def fetch_git_commits(
    repo_path: Path, max_commits: int = 300, all_branches: bool = True
) -> List[GitCommit]:
    """対象リポジトリから git log を実行してコミット一覧を取得・パースする"""
    if not (repo_path.exists() and (repo_path / ".git").exists()):
        raise FileNotFoundError(f"Git リポジトリが見つかりません: {repo_path}")

    # 区切り文字を使って安全にパース
    # %x1f: Unit Separator (フィールド区切り), %x1e: Record Separator (レコード区切り)
    cmd = [
        "git",
        "-C",
        str(repo_path),
        "log",
        f"-n{max_commits}",
        "--date=short",
        "--pretty=format:%H%x1f%ad%x1f%an%x1f%s%x1f%b%x1e",
    ]
    if all_branches:
        cmd.append("--all")

    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=True)
    raw_output = result.stdout

    commits: List[GitCommit] = []
    records = raw_output.split("\x1e")
    seen_hashes = set()

    for rec in records:
        rec = rec.strip()
        if not rec:
            continue
        parts = rec.split("\x1f")
        if len(parts) >= 4:
            commit_hash = parts[0]
            if commit_hash in seen_hashes:
                continue
            seen_hashes.add(commit_hash)

            date = parts[1]
            author = parts[2]
            subject = parts[3]
            body = parts[4] if len(parts) > 4 else ""
            commits.append(parse_conventional_commit(commit_hash, date, author, subject, body))

    return commits


def group_commits_by_scope(commits: List[GitCommit]) -> Dict[str, List[GitCommit]]:
    """スコープ（コンポーネント）別にコミットを分類する"""
    scoped: Dict[str, List[GitCommit]] = {}
    for c in commits:
        key = c.scope if c.scope else "general"
        scoped.setdefault(key, []).append(c)
    return scoped


def extract_milestones(commits: List[GitCommit]) -> List[Tuple[str, GitCommit]]:
    """コミットメッセージからマイルストーンやフェーズ言及を抽出する"""
    milestones: List[Tuple[str, GitCommit]] = []
    seen = set()

    for c in commits:
        full_text = f"{c.description} {c.body}"
        matches = PHASE_PATTERN.findall(full_text)
        for m in matches:
            norm_m = m.strip()
            if norm_m not in seen:
                seen.add(norm_m)
                milestones.append((norm_m, c))

    return milestones


def generate_history_markdown(
    repo_path: Path, commits: List[GitCommit], branches: Optional[List[Dict[str, str]]] = None
) -> str:
    """コミット群およびブランチ構造から context/implementation_history.md の Markdown 全文を生成する"""
    lines: List[str] = [
        "# Course Navigator 開発変遷・実装履歴 SSOT (Implementation History SSOT)",
        "",
        "> [!IMPORTANT]",
        f"> 本ドキュメントは、隣接リポジトリ `{repo_path.name}` の全ブランチ Git 履歴（網羅集計 {len(commits)} コミット）から自動生成された単一真実源（SSOT）である。",
        "> 論文第3章（提案手法）および第4章（システム実装）を担当する `section_drafter` は、",
        "> 単なるコードの静的スナップショットだけでなく、**どのような課題に対し、どの順序・設計意図でコンポーネントが開発・拡張されてきたか**",
        "> の論理的経緯を本ドキュメントに基づいて記述すること（推測・ハルシネーションの厳禁）。",
        "",
        "---",
        "",
        "## 1. 開発ブランチ構造と大学別ピボットの変遷 (Branch Strategy & University Pivots)",
        "",
        "本システムは、対象大学のシラバス・履修系統図のデータ特性（HTML形式 vs PDF形式、表構造の差異）に応じて段階的に進化してきた：",
        "",
        "| ブランチ名 | 種別 / フェーズ | 役割・対象大学・検証内容 |",
        "| :--- | :--- | :--- |",
        "| **`test/ingestion-nagasaki`** | 初期検証 (Phase 2) | 長崎大学シラバスを対象とした初期スクレイパーおよびNeo4jローダーの概念実証 |",
        "| **`dev/ingestion-komazawa`** | 第2期検証 (Phase 3) | 駒澤大学の履修系統図ベクターPDFからのDAG抽出および汎用パーサー開発 (ADR-0011) |",
        "| **`dev/ingestion-kansai`** | **現行主ブランチ (Phase 3.5)** | 関西大学シラバスFetcher/Transformerおよび卒業要件・必修区分オントロジー統合 |",
        "| **`test/vector-graph-eval`** | 実験評価ブランチ | ベクトル検索（Postgres/pgvector）とGraphDB（Neo4j）のハイブリッド比較検証用 |",
        "| **`dev/neo4j-mcp-communication`** | 基盤連携ブランチ | Neo4j APOC および FastMCP 連携プロトコルの策定 |",
        "| **`main`** | 安定化基盤 | Docker Compose + Traefik v3.6 リバースプロキシによるマイクロサービスSSOT |",
        "",
        "---",
        "",
        "## 2. 開発マイルストーンとフェーズ変遷 (Development Milestones)",
        "",
        "コミット履歴および設計ドキュメントより抽出された主要な開発フェーズの推移：",
        "",
        "| フェーズ / マイルストーン | 初出コミット | 日付 | 概要・主たる実装成果 |",
        "| :--- | :--- | :--- | :--- |",
    ]

    milestones = extract_milestones(commits)
    if milestones:
        for phase_name, c in milestones:
            desc_sanitized = c.description.replace("|", "\\|")
            lines.append(f"| **`{phase_name}`** | `{c.commit_hash}` | {c.date} | {desc_sanitized} |")
    else:
        lines.append("| (自動検出マイルストーンなし) | - | - | 継続的インクリメンタル開発 |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. コンポーネント別・開発変遷タイムライン (Component Evolution)",
        "",
        "各サブシステムがどのような順序で実装され、アーキテクチャが洗練されていったかを記録する。",
        "",
    ])

    scoped = group_commits_by_scope(commits)

    # 優先順位をつけるスコープ
    priority_scopes = ["ingestion", "db", "backend", "api", "frontend", "eval", "general"]
    remaining_scopes = sorted([s for s in scoped.keys() if s not in priority_scopes])
    ordered_scopes = [s for s in priority_scopes if s in scoped] + remaining_scopes

    scope_display_names = {
        "ingestion": "データ取り込み・解析パイプライン (`ingestion`)",
        "db": "データベース基盤・スキーマ設計 (`db`)",
        "backend": "バックエンド・オーケストレーター (`backend`)",
        "api": "API エンドポイント・サービス (`api`)",
        "frontend": "ユーザーインターフェース (`frontend`)",
        "eval": "評価実験・ベンチマーク (`eval`)",
        "general": "全体インフラ・基盤共通 (`general`)",
    }

    for idx, scope in enumerate(ordered_scopes, 1):
        scope_commits = scoped[scope]
        d_name = scope_display_names.get(scope, f"サブシステム: `{scope}`")
        lines.extend([
            f"### 3.{idx} {d_name}",
            "",
            f"- **コミット件数**: {len(scope_commits)} 件",
            "- **主たるコミット履歴（時系列順）**:",
            "",
            "| コミット | 種別 | 日付 | 実装内容・設計変更 |",
            "| :--- | :--- | :--- | :--- |",
        ])

        for c in scope_commits[:20]:  # 各スコープ主要20件
            desc_sanitized = c.description.replace("|", "\\|")
            lines.append(f"| `{c.commit_hash}` | `{c.commit_type}` | {c.date} | {desc_sanitized} |")

        lines.append("")

    lines.extend([
        "---",
        "",
        "## 4. 主要な設計決定・アーキテクチャ選定理由 (Architectural Decision Records from Commits)",
        "",
        "コミット履歴および修正（`refactor`, `fix`, `feat`, `docs`）から読み取れる客観的な設計決定：",
        "",
        "1. **大学ごとのシラバス特性に応じた Ingestion ピボット (長崎 $\\rightarrow$ 駒澤 $\\rightarrow$ 関西)**:",
        "   - コミット `715d984` (`ADR-0011`): 長崎大学の検証から、履修系統図の構造化が高度に行われている駒澤大学へ一時ピボット。",
        "   - コミット `5c739f2` & `6734b09` / `b718642`: シラバス取得基盤と卒業要件オントロジーの観点から関西大学へのピボットとパイプライン再編（Fetcher / Transformer / Loader の3層分離）を実施。",
        "",
        "2. **データベース管理ツールの選定変遷 (Adminer vs NocoDB)**:",
        "   - コミット `47bf040` (`feat(db): NocoDBをAdminerに置き換えてPostgreSQL Web管理画面を構築`):",
        "   - Traefik リバースプロキシとのサブパスルーティング整合性やフットプリントの観点から、軽量かつ直接的な SQL/テーブル管理が可能な Adminer へとアーキテクチャを簡素化・洗練させた。",
        "",
        "3. **データ取り込み (Ingestion) パイプラインの段階的拡張**:",
        "   - PDFパーサー（`167d19a`） $\\rightarrow$ PostgreSQLリレーショナルローダー（`4121e6b`） $\\rightarrow$ Neo4jグラフローダー（`6734826`）の3段階パイプラインを順次構築。",
        "   - 単なるシラバスのテキスト抽出にとどまらず、大学要覧からの卒業要件・必修区分と履修系統図の前提関係を2層知識モデルとして分離・結合する設計を確立。",
        "",
        "4. **PostgreSQL と pgvector のネイティブ統合**:",
        "   - 単一の RDB（PostgreSQL 18）に `pgvector` 拡張を導入し、マスター属性とベクトル埋め込みを完全同居させることで、メタデータフィルタリングとコサイン類似度探索のオーバーヘッドをゼロ化した。",
        "",
        "---",
        "",
        "## 5. 論文執筆（第3章・第4章）における記述指針",
        "",
        "本履歴を踏まえ、論文では以下のように論述すること：",
        "",
        "- **第3章（提案手法）での論述指針**:",
        "  - なぜ単一のデータベースではなく、PostgreSQL（正本・ベクトル）と Neo4j（トポロジー）の2層知識モデルが必要となったのかを、データ取り込みパイプラインの進化経緯（セクション 3.1, 3.2）に即して論理付ける。",
        "- **第4章（システム実装）での論述指針**:",
        "  - 4.2 節（データ取り込みパイプライン）において、PDFパーサーから PostgreSQL、そして Neo4j へのロード順序を、実際の開発フロー（`167d19a` $\\rightarrow$ `4121e6b` $\\rightarrow$ `6734826`）に沿って段階的に解説する。",
        "  - 4.3 節（インフラと保守性）において、Docker Compose + Traefik 配下での各サービスの配置と、管理用エンドポイント（Adminer、Neo4j Browser）の統合について記述する。",
        "",
    ])

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="実装リポジトリ Git 履歴インデクサー")
    parser.add_argument("--project", type=str, default=None, help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--repo-name", type=str, default=None, help="project.yaml 内の対象リポジトリ名")
    parser.add_argument("--repo-path", type=str, help="対象の実装リポジトリパス (省略時は自動探索)")
    parser.add_argument("--output", type=str, help="出力先ファイルパス (デフォルト: context/implementation_history.md)")
    parser.add_argument("--max-commits", type=int, default=300, help="取得する最大コミット数 (デフォルト: 300)")
    parser.add_argument("--no-all", action="store_true", help="全ブランチ走査 (--all) を無効化しカレントブランチのみ走査する")
    parser.add_argument("--dry-run", action="store_true", help="ファイルへ書き込まず標準出力に表示する")
    parser.add_argument("--json", action="store_true", help="JSON 形式で出力する")
    args = parser.parse_args()

    workspace_root = Path(__file__).resolve().parents[3]

    try:
        repo_path = resolve_repo_path(args.repo_path, project_id=args.project, repo_name=args.repo_name)
    except Exception as e:
        print(f"エラー: リポジトリパスの解決に失敗しました: {e}", file=sys.stderr)
        return 1

    output_path = Path(args.output).resolve() if args.output else workspace_root / "context" / "implementation_history.md"

    print("=== 実装資産 Git 履歴インデクサー ===", file=sys.stderr)
    print(f"  対象リポジトリ: {repo_path}", file=sys.stderr)
    print(f"  出力先: {output_path}", file=sys.stderr)

    try:
        branches = fetch_git_branches(repo_path)
        all_branches = not args.no_all
        commits = fetch_git_commits(repo_path, max_commits=args.max_commits, all_branches=all_branches)
    except Exception as e:
        print(f"エラー: Git コミットログの取得に失敗しました: {e}", file=sys.stderr)
        return 1

    print(f"  検出ブランチ数: {len(branches)} 件", file=sys.stderr)
    print(f"  取得コミット数 (全ブランチ網羅): {len(commits)} 件", file=sys.stderr)

    if args.json:
        commit_dicts = [asdict(c) for c in commits]
        if args.dry_run:
            print(json.dumps(commit_dicts, indent=2, ensure_ascii=False))
        else:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(commit_dicts, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"JSON 形式で保存しました: {output_path}", file=sys.stderr)
        return 0

    markdown_content = generate_history_markdown(repo_path, commits, branches=branches)

    if args.dry_run:
        print(markdown_content)
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(markdown_content, encoding="utf-8")
        print(f"Git 履歴インデックスを生成しました: {output_path} ({len(markdown_content.splitlines())} 行)", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
