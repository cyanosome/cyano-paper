#!/usr/bin/env python3
# scripts/audit_paper.py - 学術論文バジェット・禁則表現・引用突合 総合監査スクリプト
#
# 仕様準拠:
#   - ADR-0004: SSOTコンテキスト管理および用語統制
#   - ADR-0006: 客観的学術表現リライト規則 (Rule R1〜R4) および引用キー実在性検査
#   - ADR-0007: 不変コアアンカー・三角論理突合
#   - ADR-0008: 実験数値捏造防止・「妥当性への脅威」配置義務
#   - ADR-0009: 重大度欠陥スコア U(t) 算出ロジック
#
# 使い方:
#   uv run python scripts/audit_paper.py
#   uv run python scripts/audit_paper.py --target-dir sample_src
#   uv run python scripts/audit_paper.py --json
#   uv run python scripts/audit_paper.py --strict

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

try:
    import yaml
except ImportError:
    yaml = None  # Fallback if PyYAML not installed

try:
    from backend.engine.guards.validate_anchor import validate_anchor_file
except ImportError:
    try:
        from backend.engine.guards.validate_anchor import validate_anchor_file
    except ImportError:
        validate_anchor_file = None

try:
    from backend.engine.guards.lint_guards import (
        extract_ssot_vocabulary,
        infer_chapter_role,
        load_lint_policy,
        mask_non_prose,
        run_all_guards,
    )
except ImportError:
    from backend.engine.guards.lint_guards import (
        extract_ssot_vocabulary,
        infer_chapter_role,
        load_lint_policy,
        mask_non_prose,
        run_all_guards,
    )

try:
    from backend.engine.guards.slot_validator import run_slot_validations
except ImportError:
    from backend.engine.guards.slot_validator import run_slot_validations

try:
    from backend.engine.context.project_context import PaperContext, resolve_paper_context
except ImportError:
    from backend.engine.context.project_context import PaperContext, resolve_paper_context


# ANSI カラーコード
class Color:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    CYAN = "\033[36m"
    GRAY = "\033[90m"


def colorize(text: str, color: str) -> str:
    if not sys.stdout.isatty():
        return text
    return f"{color}{text}{Color.RESET}"


@dataclass
class Finding:
    severity: str  # BLOCKER (10.0), MAJOR (3.0), MINOR (0.5), INFO (0.0)
    category: str
    file: str
    line: int | None
    message: str
    snippet: str = ""

    @property
    def weight(self) -> float:
        if self.severity == "BLOCKER":
            return 10.0
        elif self.severity == "MAJOR":
            return 3.0
        elif self.severity == "MINOR":
            return 0.5
        return 0.0


@dataclass
class ChapterBudget:
    file_name: str
    title: str
    min_chars: int
    max_chars: int
    target_page: float


DEFAULT_CHAPTERS: list[ChapterBudget] = [
    ChapterBudget("00_abstract.md", "00 アブストラクト", 400, 600, 0.4),
    ChapterBudget("01_introduction.md", "01 はじめに", 1100, 1600, 0.8),
    ChapterBudget("02_related_work.md", "02 関連研究", 850, 1300, 0.7),
    ChapterBudget("03_proposed_method.md", "03 提案手法", 1700, 2400, 1.4),
    ChapterBudget("04_implementation.md", "04 実装", 750, 1150, 0.7),
    ChapterBudget("05_evaluation.md", "05 実験と考察", 1400, 2100, 1.4),
    ChapterBudget("06_conclusion.md", "06 おわりに", 500, 800, 0.4),
]


# 禁則語・表現の辞書定義
# (severity, category, pattern, description)
LINT_RULES = [
    # 1. 用語統制 & 敬体排除 (BLOCKER)
    ("BLOCKER", "禁止呼称", r"本システム", "自己提案物の呼称は『提案手法』または『提案システム』に統一してください。"),
    ("BLOCKER", "禁止呼称", r"自作ツール", "客観的呼称『提案手法』等を使用してください。"),
    ("BLOCKER", "禁止呼称", r"我々の(?:手法|アプローチ|提案)", "主観的代名詞『我々』を避け、『提案手法』等を使用してください。"),
    ("BLOCKER", "禁止呼称", r"開発ツール", "『提案手法』等の学術呼称を使用してください。"),
    ("BLOCKER", "禁止呼称", r"筆者ら(?:の)?", "自己言及を排し、『提案手法』等を使用してください。"),
    ("BLOCKER", "敬体混入", r"です[。．]", "学術論文は常体（である・だ調）で統一してください。"),
    ("BLOCKER", "敬体混入", r"ます[。．]", "学術論文は常体（である・だ調）で統一してください。"),
    ("BLOCKER", "敬体混入", r"でした[。．]", "学術論文は常体（である・だ調）で統一してください。"),
    ("BLOCKER", "敬体混入", r"ました[。．]", "学術論文は常体（である・だ調）で統一してください。"),
    ("BLOCKER", "敬体混入", r"でしょう[。．]", "推量敬体を排し、常体または客観的根拠を示してください。"),
    ("BLOCKER", "敬体混入", r"ません[。．]", "学術論文は常体（である・だ調）で統一してください。"),

    # 2. Rule R1: 主観的推測・感想の排除 (MAJOR)
    ("MAJOR", "Rule R1 (主観推量)", r"と思われる", "事実断定（〜を示す）または根拠付き推察（〜に起因すると推察される）へ置換してください。"),
    ("MAJOR", "Rule R1 (主観推量)", r"と感じられる", "主観的感想を排し、定量的根拠を記述してください。"),
    ("MAJOR", "Rule R1 (主観推量)", r"かもしれない", "曖昧な推測を排し、定量的事実または限定条件を明記してください。"),
    ("MAJOR", "Rule R1 (主観推量)", r"ではないだろうか", "反語・修辞的疑問を排し、客観的に論述してください。"),
    ("MAJOR", "Rule R1 (主観推量)", r"と考える", "主観的思考を排し、論理的推察または事実として述べてください。"),
    ("MAJOR", "Rule R1 (主観推量)", r"と考えられる", "根拠を明示し、『〜と推察される』または断定表現へリライトしてください。"),

    # 3. Rule R2: 感情的強調副詞の定量数値化 (MAJOR)
    ("MAJOR", "Rule R2 (感情的副詞)", r"劇的に", "感情的強調を排し、倍率・改善率（例: 1.85倍）や統計的有意水準 p値を明記してください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"圧倒的に", "定量的数値（差分ポイント等）に置き換えてください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"驚異的な", "客観的測定結果を明記してください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"非常に", "定量的な比較数値（〜%向上など）に置換してください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"明らかに", "実験結果（図/表X）を主語にして客観的に示してください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"当然ながら", "主観的予断を排し、論理的導出プロセスを記述してください。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"ものすごく", "口語的強調表現は使用禁止です。"),
    ("MAJOR", "Rule R2 (感情的副詞)", r"格段に", "定量的数値を明記してください。"),

    # 4. Rule R3: 冗長なサ変名詞・可能表現 (MINOR)
    ("MINOR", "Rule R3 (冗長サ変名詞)", r"を行うことが可能", "『〜できる』へ簡潔化してください。"),
    ("MINOR", "Rule R3 (冗長サ変名詞)", r"を実行する", "動詞化（例: 解析を実行する → 解析する）して簡潔化してください。"),
    ("MINOR", "Rule R3 (冗長サ変名詞)", r"(?:解析|最適化|評価|検証|実装)を行う", "『〜する』（例: 最適化する）へ簡潔化してください。"),
]


class PaperAuditor:
    def __init__(
        self,
        repo_root: Path,
        target_dir: str | None = "src",
        bib_file: str | None = None,
        config_file: str | None = None,
        anchor_file: str | None = None,
        phase: str | None = None,
        citation_mode: str | None = None,
        project_id: str | None = None,
        paper_id: str | None = None,
    ):
        self.repo_root = repo_root
        self.context: PaperContext = resolve_paper_context(
            repo_root=repo_root,
            project_id=project_id,
            paper_id=paper_id,
            target_dir=target_dir if not (project_id and paper_id and target_dir == "src") else None,
            bib_file=bib_file,
            config_file=config_file,
            anchor_file=anchor_file,
            phase=phase,
            citation_mode=citation_mode,
        )
        self.target_dir = self.context.src_dir
        self._explicit_bib_file = bib_file
        self.config_path = self.context.config_path
        self.anchor_path = self.context.anchor_path
        self.phase = self.context.writing_phase
        self.citation_mode = self.context.citation_mode
        self.max_pages = self.context.max_pages
        self.bib_path = self.context.bib_path
        self.chapters = [
            ChapterBudget(
                file_name=c.file_name,
                title=c.title,
                min_chars=c.min_chars,
                max_chars=c.max_chars,
                target_page=c.target_page,
            )
            for c in self.context.chapters
        ]
        self.lint_policy = load_lint_policy(repo_root)
        self._ssot_corpus: str = ""
        self._explicit_terms: set[str] = set()
        self._full_corpus_masked: str = ""

        self.findings: list[Finding] = []
        self.chapter_stats: list[dict[str, Any]] = []

        # 集合
        self.defined_bib_keys: set[str] = set()
        self.used_bib_keys: dict[str, list[tuple[str, int]]] = {}  # key -> [(file, line)]

        self.defined_labels: dict[str, set[str]] = {"fig": set(), "tbl": set(), "eq": set(), "lst": set()}
        self.used_labels: dict[str, list[tuple[str, int, str]]] = {"fig": [], "tbl": [], "eq": [], "lst": []}

        self.total_pure_chars = 0
        self.total_lines = 0

    def load_config(self) -> None:
        """target_conf.yaml が存在する場合は読み込む"""
        if not self.config_path.exists() or yaml is None:
            if self.phase is None:
                self.phase = "ideation"
            if self.citation_mode is None:
                self.citation_mode = "llm_assisted"
            return
        try:
            with open(self.config_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            if data and isinstance(data, dict):
                fc = data.get("format_constraints", {})
                if self.phase is None:
                    self.phase = fc.get("writing_phase", "ideation")
                if self.citation_mode is None:
                    self.citation_mode = fc.get("citation_mode", "llm_assisted")
                if isinstance(fc.get("max_pages"), int) and fc["max_pages"] > 0:
                    self.max_pages = fc["max_pages"]
        except Exception:
            if self.phase is None:
                self.phase = "ideation"
            if self.citation_mode is None:
                self.citation_mode = "llm_assisted"
        if self.phase is None:
            self.phase = "ideation"
        if self.citation_mode is None:
            self.citation_mode = "llm_assisted"
        self.phase = str(self.phase).lower().strip()
        self.citation_mode = str(self.citation_mode).lower().strip()

    def load_bibliography(self) -> None:
        """bib/references.bib から定義済み引用キーを抽出"""
        if not self.bib_path.exists():
            self.findings.append(
                Finding(
                    severity="BLOCKER",
                    category="書誌DB欠損",
                    file=str(self.bib_path.relative_to(self.repo_root)),
                    line=None,
                    message=f"参考文献データベース '{self.bib_path.name}' が存在しません。",
                )
            )
            return

        bib_text = self.bib_path.read_text(encoding="utf-8")
        # @article{key, @inproceedings{key, 等
        pattern = re.compile(r"@\w+\s*\{\s*([a-zA-Z0-9_\-\:\.]+)\s*,", re.MULTILINE)
        for match in pattern.finditer(bib_text):
            self.defined_bib_keys.add(match.group(1))

    def clean_markdown_content(self, text: str, is_abstract: bool = False) -> str:
        """HTMLコメントやYAML frontmatterを除去した本文を返す"""
        # HTMLコメント除外
        cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        if is_abstract:
            # YAML frontmatter があれば abstract の値のみ抽出
            match = re.search(r"abstract:\s*\|\s*(.*?)(?=\n[a-zA-Z0-9_\-]+:|\z)", cleaned, flags=re.DOTALL)
            if match:
                cleaned = match.group(1)
            else:
                # 一般的な frontmatter (--- ... ---) を除外
                cleaned = re.sub(r"^---.*?---\s*", "", cleaned, flags=re.DOTALL)
        return cleaned

    def audit_chapter_file(self, ch: ChapterBudget) -> None:
        file_path = self.target_dir / ch.file_name
        rel_path = file_path.relative_to(self.repo_root)

        if not file_path.exists():
            self.chapter_stats.append({
                "file": ch.file_name,
                "title": ch.title,
                "status": "未作成",
                "chars": 0,
                "lines": 0,
                "target_page": ch.target_page,
            })
            self.findings.append(
                Finding(
                    severity="MAJOR",
                    category="未作成章",
                    file=str(rel_path),
                    line=None,
                    message=f"章ファイル '{ch.file_name}' が存在しません。",
                )
            )
            return

        raw_content = file_path.read_text(encoding="utf-8")
        is_abstract = ch.file_name == "00_abstract.md"
        clean_content = self.clean_markdown_content(raw_content, is_abstract=is_abstract)

        # 文字数・行数カウント
        pure_chars = len(re.sub(r"\s+", "", clean_content))
        lines = len(clean_content.splitlines())
        self.total_pure_chars += pure_chars
        self.total_lines += lines

        # バジェット評価
        status = "適正範疇"
        if pure_chars == 0:
            status = "空ファイル"
            self.findings.append(Finding("MAJOR", "空ファイル", str(rel_path), None, "ファイル本文が空です。"))
        elif pure_chars < ch.min_chars:
            if self.phase == "ideation":
                status = f"執筆中 ({pure_chars}/{ch.min_chars})"
            else:
                status = f"不足 ({pure_chars}/{ch.min_chars})"
        elif pure_chars > ch.max_chars:
            if self.phase == "ideation":
                status = f"発散記述中 ({pure_chars}/{ch.max_chars})"
                self.findings.append(
                    Finding(
                        "INFO",
                        "バジェット参考",
                        str(rel_path),
                        None,
                        f"[Ideation Phase] 現在文字数は上限を超過しています ({pure_chars} > {ch.max_chars} 字)。アイデア発散フェーズのため減点対象外です。",
                    )
                )
            else:
                status = f"超過 ({pure_chars}/{ch.max_chars})"
                self.findings.append(
                    Finding(
                        "MAJOR",
                        "バジェット超過",
                        str(rel_path),
                        None,
                        f"文字数が上限を超過しています ({pure_chars} > {ch.max_chars} 字)。6P厳格制約のため圧縮が必要です。",
                    )
                )

        self.chapter_stats.append({
            "file": ch.file_name,
            "title": ch.title,
            "status": status,
            "chars": pure_chars,
            "lines": lines,
            "target_page": ch.target_page,
        })

        # 1. 図・表・数式・リストのラベル定義抽出
        for m in re.finditer(r"\{#fig:([^}\s]+)", raw_content):
            self.defined_labels["fig"].add(m.group(1))
        for m in re.finditer(r"\{#tbl:([^}\s]+)", raw_content):
            self.defined_labels["tbl"].add(m.group(1))
        for m in re.finditer(r"\{#eq:([^}\s]+)", raw_content):
            self.defined_labels["eq"].add(m.group(1))
        for m in re.finditer(r"\{#lst:([^}\s]+)", raw_content):
            self.defined_labels["lst"].add(m.group(1))

        # 2. 参照の抽出 (@fig:xxx, @tbl:xxx, @eq:xxx, @lst:xxx)
        for idx, line in enumerate(raw_content.splitlines(), start=1):
            for m in re.finditer(r"@fig:([a-zA-Z0-9_\-]+)", line):
                self.used_labels["fig"].append((str(rel_path), idx, m.group(1)))
            for m in re.finditer(r"@tbl:([a-zA-Z0-9_\-]+)", line):
                self.used_labels["tbl"].append((str(rel_path), idx, m.group(1)))
            for m in re.finditer(r"@eq:([a-zA-Z0-9_\-]+)", line):
                self.used_labels["eq"].append((str(rel_path), idx, m.group(1)))
            for m in re.finditer(r"@lst:([a-zA-Z0-9_\-]+)", line):
                self.used_labels["lst"].append((str(rel_path), idx, m.group(1)))

            # 3. 引用キーの抽出: [@key], [@key1; @key2], [@key, p.10]
            for cite_block in re.finditer(r"\[@([^\]]+)\]", line):
                inner = cite_block.group(1)
                # 分割処理 (; で区切られた複数引用に対応)
                for part in re.split(r";\s*", inner):
                    part_clean = part.strip()
                    if not part_clean:
                        continue
                    # @key または -@key の key 部分を抽出
                    key_match = re.search(r"@?([a-zA-Z0-9_\-\:\.]+)", part_clean)
                    if key_match:
                        k = key_match.group(1)
                        if k.lower().startswith(("fig:", "tbl:", "eq:", "lst:", "sec:")):
                            continue
                        if k not in self.used_bib_keys:
                            self.used_bib_keys[k] = []
                        self.used_bib_keys[k].append((str(rel_path), idx))

            # 4. 禁則語・文体ルールの行単位検査 (コードブロックおよびコメント行を除外)
            stripped_line = line.strip()
            if stripped_line.startswith("```") or stripped_line.startswith("<!--"):
                continue

            for sev, cat, pat, msg in LINT_RULES:
                if re.search(pat, line):
                    self.findings.append(
                        Finding(
                            severity=sev,
                            category=cat,
                            file=str(rel_path),
                            line=idx,
                            message=f"{msg} (検知パターン: '{pat}')",
                            snippet=stripped_line[:60],
                        )
                    )

        # 5. 評価章の「妥当性への脅威」配置検証 (ADR-0008)
        if infer_chapter_role(ch.file_name) == "evaluation":
            if not re.search(r"(?:妥当性への脅威|Threats to Validity)", raw_content, re.IGNORECASE):
                self.findings.append(
                    Finding(
                        severity="MAJOR",
                        category="ADR-0008違反",
                        file=str(rel_path),
                        line=None,
                        message="第5章に『妥当性への脅威（Threats to Validity）』節が配置されていません（内的・外的妥当性の議論が必要です）。",
                    )
                )

        # 6. strict フェーズ限定の 4大決定論的ガード (造語・括弧併記・非中立表現・過剰な表)
        chapter_role = infer_chapter_role(ch.file_name)
        guard_findings = run_all_guards(
            phase=self.phase,
            chapter_role=chapter_role,
            rel_path=str(rel_path),
            raw_text=raw_content,
            full_corpus_masked=self._full_corpus_masked or mask_non_prose(raw_content),
            ssot_corpus=self._ssot_corpus,
            explicit_terms=self._explicit_terms,
            max_pages=self.max_pages,
            policy=self.lint_policy,
        )
        for gf in guard_findings:
            self.findings.append(
                Finding(
                    severity=gf.severity,
                    category=gf.category,
                    file=gf.file,
                    line=gf.line,
                    message=gf.message,
                    snippet=gf.snippet,
                )
            )

        # 7. 空欄スロット残存検査 (ideation=INFO, strict=BLOCKER) & 並列引用過多検知
        slot_findings = run_slot_validations(
            phase=self.phase,
            rel_path=str(rel_path),
            raw_text=raw_content,
        )
        for sf in slot_findings:
            self.findings.append(
                Finding(
                    severity=sf.severity,
                    category=sf.category,
                    file=sf.file,
                    line=sf.line,
                    message=sf.message,
                    snippet=sf.snippet,
                )
            )

    def audit_cross_references(self) -> None:
        """相互参照の未定義チェック"""
        for kind, name in [("fig", "図参照"), ("tbl", "表参照"), ("eq", "数式参照"), ("lst", "コード参照")]:
            defined = self.defined_labels[kind]
            for file, line, label in self.used_labels[kind]:
                if label not in defined:
                    self.findings.append(
                        Finding(
                            severity="BLOCKER",
                            category="未定義相互参照",
                            file=file,
                            line=line,
                            message=f"未定義の{name} '@{kind}:{label}' が使用されています（対応する '{{#{kind}:{label}}}' が定義されていません）。",
                            snippet=f"@{kind}:{label}",
                        )
                    )

    def audit_citations(self) -> None:
        """引用キーの実在性照合 (ADR-0006)"""
        # 未解決引用 (K_missing = K_used - K_bib)
        bib_rel = str(self.bib_path.relative_to(self.repo_root).as_posix())
        for used_key, occurrences in self.used_bib_keys.items():
            if used_key not in self.defined_bib_keys:
                msg = (
                    f"引用キー '[@{used_key}]' は人間検証済み '{bib_rel}' に存在しません (verified_only モード)。"
                    "一次文献を確認のうえ verify_citations.py で承認するか、本文から除去してください。"
                    if self.citation_mode == "verified_only"
                    else f"未定義の文献引用キー '[@{used_key}]' が使用されています。{bib_rel} にエントリを追加してください。"
                )
                for file, line in occurrences:
                    self.findings.append(
                        Finding(
                            severity="BLOCKER",
                            category="未検証引用 (Verified-Only)" if self.citation_mode == "verified_only" else "未解決引用 [?]",
                            file=file,
                            line=line,
                            message=msg,
                            snippet=f"[@{used_key}]",
                        )
                    )

        # 未使用文献の通知 (K_unused = K_bib - K_used)
        unused_keys = self.defined_bib_keys - set(self.used_bib_keys.keys())
        for k in sorted(unused_keys):
            self.findings.append(
                Finding(
                    severity="INFO",
                    category="未使用文献",
                    file=bib_rel,
                    line=None,
                    message=f"文献キー '{k}' は {bib_rel} に定義されていますが、本文中で一度も引用されていません。",
                )
            )

    def audit_anchor(self) -> None:
        """ADR-0007 / ADR-0011: 不変コアアンカーのスキーマ・セマンティック適合性を検査"""
        if not self.anchor_path.exists():
            self.findings.append(
                Finding(
                    severity="BLOCKER",
                    category="アンカー欠損",
                    file=str(self.anchor_path.relative_to(self.repo_root)) if self.anchor_path.is_relative_to(self.repo_root) else str(self.anchor_path),
                    line=None,
                    message=f"不変コアアンカーファイル '{self.anchor_path.name}' が存在しません。SSOTデータ契約を確立してください。",
                )
            )
            return

        if validate_anchor_file is None:
            self.findings.append(
                Finding(
                    severity="MAJOR",
                    category="バリデータ未ロード",
                    file=str(self.anchor_path.relative_to(self.repo_root)) if self.anchor_path.is_relative_to(self.repo_root) else str(self.anchor_path),
                    line=None,
                    message="scripts/validate_anchor.py をインポートできませんでした。jsonschema がインストールされているか確認してください。",
                )
            )
            return

        schema_path = self.repo_root / "templates" / "schemas" / "anchor.schema.json"
        if not schema_path.exists():
            alt_schema = self.repo_root / "context" / "schema" / "anchor.schema.json"
            if alt_schema.exists():
                schema_path = alt_schema
            else:
                schema_path = Path(__file__).resolve().parents[3] / "templates" / "schemas" / "anchor.schema.json"
        is_valid, errors = validate_anchor_file(self.anchor_path, schema_path)

        file_label = str(self.anchor_path.relative_to(self.repo_root)) if self.anchor_path.is_relative_to(self.repo_root) else str(self.anchor_path)
        if is_valid:
            self.findings.append(
                Finding(
                    severity="INFO",
                    category="アンカー契約整合",
                    file=file_label,
                    line=None,
                    message="不変コアアンカーはスキーマおよびセマンティック整合性規則に完全に適合しています。",
                )
            )
        else:
            for err in errors:
                self.findings.append(
                    Finding(
                        severity="BLOCKER",
                        category="アンカー契約違反",
                        file=file_label,
                        line=None,
                        message=err,
                    )
                )

    def _prepare_guard_context(self) -> None:
        """4大決定論的ガード用の SSOT 語彙と全章マスク済みコーパスを構築する"""
        self._ssot_corpus, self._explicit_terms = extract_ssot_vocabulary(
            repo_root=self.repo_root,
            target_dir=self.target_dir,
            anchor_path=self.anchor_path,
            policy=self.lint_policy,
        )
        corpus_parts: list[str] = []
        for ch in self.chapters:
            fp = self.target_dir / ch.file_name
            if fp.exists():
                corpus_parts.append(mask_non_prose(fp.read_text(encoding="utf-8")))
        self._full_corpus_masked = "\n".join(corpus_parts)

    def run_audit(self) -> None:
        self.load_bibliography()
        self.audit_anchor()
        self._prepare_guard_context()
        for ch in self.chapters:
            self.audit_chapter_file(ch)
        self.audit_cross_references()
        self.audit_citations()
        self.audit_pdf_layout()

    def audit_pdf_layout(self) -> None:
        """生成済みPDFが存在する場合、画像が用紙境界をはみ出していないか幾何学的に検査する"""
        pdf_path = self.repo_root / "dist" / "paper_draft.pdf"
        if not pdf_path.exists():
            return
        try:
            import pymupdf
            doc = pymupdf.open(pdf_path)
            for pno, page in enumerate(doc):
                page_width = page.rect.width
                for img in page.get_images():
                    xref = img[0]
                    for rect in page.get_image_rects(xref):
                        if rect.x1 > page_width - 20.0:
                            self.findings.append(
                                Finding(
                                    severity="BLOCKER",
                                    category="PDF_LAYOUT_OVERFLOW",
                                    file="dist/paper_draft.pdf",
                                    line=pno + 1,
                                    message=(
                                        f"Page {pno + 1}: 図（画像 xref={xref}）が用紙右マージンをはみ出しています "
                                        f"(x1={rect.x1:.1f}pt > 許容境界 {page_width - 20.0:.1f}pt)"
                                    ),
                                    snippet=f"width={rect.width:.1f}pt, bbox={rect}",
                                )
                            )
        except Exception:
            pass

    def calculate_severity_score(self) -> tuple[float, int, int, int]:
        """ADR-0009 に基づく重大度スコア U(t) の算出
        U(t) = 10.0 * N_BLOCKER + 3.0 * N_MAJOR + 0.5 * N_MINOR
        """
        n_blocker = sum(1 for f in self.findings if f.severity == "BLOCKER")
        n_major = sum(1 for f in self.findings if f.severity == "MAJOR")
        n_minor = sum(1 for f in self.findings if f.severity == "MINOR")
        score = 10.0 * n_blocker + 3.0 * n_major + 0.5 * n_minor
        return score, n_blocker, n_major, n_minor

    def print_terminal_report(self) -> None:
        print(colorize("=" * 72, Color.CYAN))
        print(colorize("  cyano-paper: 学術論文バジェット・禁則表現・引用突合 総合監査", Color.CYAN + Color.BOLD))
        print(colorize("=" * 72, Color.CYAN))

        # 1. 章別ボリューム進捗テーブル
        print(f"\n{colorize('【章別ボリューム進捗】', Color.YELLOW + Color.BOLD)}")
        header = f"{'章名':<18} | {'文字数':>8} | {'行数':>6} | {'目標P':>6} | {'バジェット判定':<14}"
        print(colorize(header, Color.GRAY))
        print(colorize("-" * 72, Color.GRAY))

        for st in self.chapter_stats:
            stat_str = st["status"]
            if "適正" in stat_str:
                status_colored = colorize(f"{stat_str:<14}", Color.GREEN)
            elif "不足" in stat_str or "未作成" in stat_str:
                status_colored = colorize(f"{stat_str:<14}", Color.YELLOW)
            else:
                status_colored = colorize(f"{stat_str:<14}", Color.RED)

            line_str = f"{st['title']:<18} | {st['chars']:>6} 字 | {st['lines']:>5} 行 | {st['target_page']:>5.1f}P | {status_colored}"
            print(line_str)

        print(colorize("-" * 72, Color.GRAY))
        est_pages = round(self.total_pure_chars / 1800.0, 2)
        total_status = colorize(f"{self.total_pure_chars} 字 (推定 {est_pages} ページ / 上限 6.0 P)", Color.CYAN + Color.BOLD)
        print(f"合計純粋文字数: {total_status}")
        
        figs_count = len(self.defined_labels["fig"])
        tbls_count = len(self.defined_labels["tbl"])
        eqs_count = len(self.defined_labels["eq"])
        cites_count = len(self.used_bib_keys)
        print(colorize(f"要素数カウント: 図 {figs_count} 点 / 表 {tbls_count} 点 / 数式 {eqs_count} 式 / 引用文献 {cites_count} 点", Color.GRAY))

        # 2. 監査指摘一覧
        print(f"\n{colorize('【ガバナンス・文体・引用 監査結果】', Color.YELLOW + Color.BOLD)}")

        blockers = [f for f in self.findings if f.severity == "BLOCKER"]
        majors = [f for f in self.findings if f.severity == "MAJOR"]
        minors = [f for f in self.findings if f.severity == "MINOR"]
        infos = [f for f in self.findings if f.severity == "INFO"]

        if not (blockers or majors or minors):
            print(colorize("  [OK] すべての決定論的ゲート（未解決引用・未定義参照・禁則表現）をクリアしました！", Color.GREEN + Color.BOLD))
        else:
            for f in blockers:
                loc = f"{f.file}:{f.line}" if f.line else f.file
                print(f"  {colorize('[BLOCKER]', Color.RED + Color.BOLD)} ({f.category}) {loc}")
                print(f"    {f.message}")
                if f.snippet:
                    print(f"    {colorize('スニペット: ' + f.snippet, Color.GRAY)}")
            for f in majors:
                loc = f"{f.file}:{f.line}" if f.line else f.file
                print(f"  {colorize('[MAJOR]', Color.YELLOW + Color.BOLD)} ({f.category}) {loc}")
                print(f"    {f.message}")
                if f.snippet:
                    print(f"    {colorize('スニペット: ' + f.snippet, Color.GRAY)}")
            for f in minors:
                loc = f"{f.file}:{f.line}" if f.line else f.file
                print(f"  {colorize('[MINOR]', Color.CYAN)} ({f.category}) {loc}")
                print(f"    {f.message}")

        if infos:
            print(f"\n{colorize('【参考情報 (INFO)】', Color.GRAY)}")
            for f in infos:
                print(f"  [INFO] {f.message}")

        # 3. ADR-0009 重大度欠陥スコア U(t)
        score, nb, nm, nmin = self.calculate_severity_score()
        print(f"\n{colorize('【重大度欠陥スコア U(t) 判定 (ADR-0009)】', Color.YELLOW + Color.BOLD)}")
        print(f"  欠陥数: BLOCKER={nb}件, MAJOR={nm}件, MINOR={nmin}件")
        
        score_str = f"U(t) = {score:.1f}"
        if nb == 0 and nm == 0 and score <= 1.5:
            diag = colorize(f"採択基準合格 ({score_str} ≦ 1.5)", Color.GREEN + Color.BOLD)
        else:
            diag = colorize(f"要改善・リライト必要 ({score_str} > 1.5 または Blocker/Major残存)", Color.RED + Color.BOLD)
        print(f"  総合判定: {diag}")

        print(colorize("=" * 72, Color.CYAN))

    def to_json_report(self) -> str:
        score, nb, nm, nmin = self.calculate_severity_score()
        res = {
            "summary": {
                "project_id": self.context.project_id,
                "paper_id": self.context.paper_id,
                "total_chars": self.total_pure_chars,
                "estimated_pages": round(self.total_pure_chars / 1800.0, 2),
                "total_lines": self.total_lines,
                "score_u_t": score,
                "n_blocker": nb,
                "n_major": nm,
                "n_minor": nmin,
                "passed": nb == 0 and nm == 0 and score <= 1.5,
            },
            "chapters": self.chapter_stats,
            "findings": [asdict(f) for f in self.findings],
        }
        return json.dumps(res, ensure_ascii=False, indent=2)


def main() -> int:
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="学術論文バジェット・禁則表現・引用突合 総合監査スクリプト")
    parser.add_argument("--project", default=None, help="プロジェクトID (projects/<project_id>/)")
    parser.add_argument("--paper", default=None, help="論文ID (papers/<paper_id>/)")
    parser.add_argument("--target-dir", default="src", help="検査対象の原稿ディレクトリ (デフォルト: src)")
    parser.add_argument("--bib-file", default=None, help="BibTeX文献ファイルパス (未指定時は citation_mode に応じて自動選択)")
    parser.add_argument("--config-file", default=None, help="ターゲット設定ファイルパス")
    parser.add_argument("--anchor-file", default=None, help="不変コアアンカーJSONファイルパス")
    parser.add_argument("--phase", choices=["ideation", "strict"], default=None, help="執筆フェーズ (ideation / strict)")
    parser.add_argument("--citation-mode", choices=["llm_assisted", "verified_only"], default=None, help="引用検証モード")
    parser.add_argument("--json", action="store_true", help="JSON形式で出力する")
    parser.add_argument("--strict", action="store_true", help="警告（MAJOR/MINOR）も異常終了対象とする")

    args = parser.parse_args()

    # リポジトリルートを自動特定 (スクリプト位置の親ディレクトリ)
    repo_root = Path(__file__).resolve().parents[3]

    auditor = PaperAuditor(
        repo_root=repo_root,
        target_dir=args.target_dir,
        bib_file=args.bib_file,
        config_file=args.config_file,
        anchor_file=args.anchor_file,
        phase=args.phase,
        citation_mode=args.citation_mode,
        project_id=args.project,
        paper_id=args.paper,
    )

    auditor.run_audit()

    if args.json:
        print(auditor.to_json_report())
    else:
        auditor.print_terminal_report()

    score, n_blocker, n_major, n_minor = auditor.calculate_severity_score()

    # 終了コード判定
    # 決定論的ゲート: 未解決引用や未定義参照、敬体などの BLOCKER があれば exit 1
    if n_blocker > 0:
        return 1
    if args.strict and (n_major > 0 or n_minor > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
