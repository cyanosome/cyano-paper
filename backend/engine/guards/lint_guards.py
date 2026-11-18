#!/usr/bin/env python3
"""
scripts/lint_guards.py - 汎用論文執筆システム向け 4大決定論的ガード Linter

論文の質・中立性・可読性・ページ効率を損なう LLM 特有の典型ミスを
ドメイン非依存・決定論的に検知するモジュール:
  1. 括弧併記の冗長性 (PAREN_REDUNDANCY)
  2. 造語・語彙 SSOT 乖離 (TERM_DRIFT)
  3. 非中立表現・誇張・メタ記述・無根拠断定 (NON_NEUTRAL_CLAIM)
  4. 過剰な表・過大テーブル・ページ制約下の構造冗長性 (EXCESSIVE_TABLES_AND_STRUCTURE)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:
    yaml = None


@dataclass
class GuardFinding:
    severity: str  # BLOCKER, MAJOR, MINOR, INFO
    category: str
    file: str
    line: int | None
    message: str
    snippet: str = ""


@dataclass
class LintPolicy:
    allowed_terms: list[str] = field(default_factory=list)
    table_limits_by_role: dict[str, int] = field(
        default_factory=lambda: {
            "abstract": 0,
            "introduction": 0,
            "related_work": 0,
            "proposed_method": 1,
            "implementation": 1,
            "evaluation": 2,
            "conclusion": 0,
            "acknowledgements": 0,
            "default": 1,
        }
    )
    max_table_columns: int = 5
    max_table_avg_cell_chars: int = 25
    long_kanji_threshold: int = 7
    compact_page_threshold: int = 6


def load_lint_policy(repo_root: Path, policy_rel_path: str = "templates/defaults/lint_policy.yaml") -> LintPolicy:
    """templates/defaults/lint_policy.yaml が存在すれば読み込み、無ければ汎用デフォルトを返す。"""
    policy = LintPolicy()
    policy_path = repo_root / policy_rel_path
    if not policy_path.exists() or yaml is None:
        return policy
    try:
        data = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            return policy
        if isinstance(data.get("allowed_terms"), list):
            policy.allowed_terms = [str(t) for t in data["allowed_terms"] if t]
        if isinstance(data.get("table_limits_by_role"), dict):
            merged = dict(policy.table_limits_by_role)
            for k, v in data["table_limits_by_role"].items():
                if isinstance(v, int):
                    merged[str(k)] = v
            policy.table_limits_by_role = merged
        for int_key in (
            "max_table_columns",
            "max_table_avg_cell_chars",
            "long_kanji_threshold",
            "compact_page_threshold",
        ):
            val = data.get(int_key)
            if isinstance(val, int) and val > 0:
                setattr(policy, int_key, val)
    except Exception:
        return policy
    return policy


def infer_chapter_role(file_name: str) -> str:
    """章ファイル名から汎用的な役割（role）を推定する。"""
    low = file_name.lower()
    if "abstract" in low:
        return "abstract"
    if "intro" in low:
        return "introduction"
    if "related" in low or "survey" in low:
        return "related_work"
    if "method" in low or "propose" in low or "approach" in low:
        return "proposed_method"
    if "impl" in low or "arch" in low or "system" in low:
        return "implementation"
    if "eval" in low or "exp" in low or "result" in low or "disc" in low:
        return "evaluation"
    if "concl" in low or "summary" in low:
        return "conclusion"
    if "ack" in low:
        return "acknowledgements"
    return "default"


def _strip_frontmatter_preserve_lines(text: str) -> str:
    """YAML フロントマターを改行数を維持したまま空白化する。"""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            masked = ["\n" for _ in range(i + 1)]
            return "".join(masked + lines[i + 1 :])
    return text


def mask_non_prose(text: str, strip_frontmatter: bool = True) -> str:
    """
    コードブロック・HTMLコメント・数式・引用・相互参照を、
    行番号を壊さないように改行数を維持して空白マスクする。
    """
    if strip_frontmatter:
        text = _strip_frontmatter_preserve_lines(text)

    def _keep_newlines(m: re.Match[str]) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    # 1. フェンスコードブロック (```...```)
    text = re.sub(r"```[\s\S]*?```", _keep_newlines, text)
    # 2. HTML コメント
    text = re.sub(r"<!--[\s\S]*?-->", _keep_newlines, text)
    # 3. ディスプレイ数式 ($$...$$)
    text = re.sub(r"\$\$[\s\S]*?\$\$", _keep_newlines, text)
    # 4. インライン数式 ($...$)
    text = re.sub(r"\$[^$\n]+\$", _keep_newlines, text)
    # 5. インラインコード (`...`)
    text = re.sub(r"`[^`\n]+`", _keep_newlines, text)
    # 6. 画像・リンクの URL / 属性 (![alt](url){#fig:x})
    text = re.sub(r"!\[[^\]]*\]\([^)]+\)(?:\{[^}]+\})?", _keep_newlines, text)
    text = re.sub(r"\[[^\]]+\]\([^)]+\)", _keep_newlines, text)
    # 7. 引用キー ([@key]) と相互参照 ({#id})
    text = re.sub(r"\[@[^\]]+\]", _keep_newlines, text)
    text = re.sub(r"\{#[a-zA-Z0-9_:\-]+\}", _keep_newlines, text)
    return text


def _collect_strings_from_json(obj: Any, out: list[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, list):
        for item in obj:
            _collect_strings_from_json(item, out)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_strings_from_json(v, out)


def extract_ssot_vocabulary(
    repo_root: Path,
    target_dir: Path,
    anchor_path: Path | None = None,
    policy: LintPolicy | None = None,
) -> tuple[str, set[str]]:
    """
    00_abstract.md (YAML abstract/keywords) と anchor.json から
    承認済み語彙ソーステキストおよび語彙セットを抽出する。
    """
    ssot_chunks: list[str] = []
    explicit_terms: set[str] = set(policy.allowed_terms if policy else [])

    abs_file = target_dir / "00_abstract.md"
    if abs_file.exists():
        raw = abs_file.read_text(encoding="utf-8")
        lines = raw.splitlines()
        if lines and lines[0].strip() == "---" and yaml is not None:
            end_idx = None
            for i in range(1, len(lines)):
                if lines[i].strip() == "---":
                    end_idx = i
                    break
            if end_idx is not None:
                fm_text = "\n".join(lines[1:end_idx])
                try:
                    meta = yaml.safe_load(fm_text) or {}
                    if isinstance(meta, dict):
                        for key in ("title", "abstract"):
                            if isinstance(meta.get(key), str):
                                ssot_chunks.append(meta[key])
                        if isinstance(meta.get("keywords"), list):
                            for kw in meta["keywords"]:
                                if isinstance(kw, str) and kw.strip():
                                    explicit_terms.add(kw.strip())
                                    ssot_chunks.append(kw.strip())
                except Exception:
                    pass
        ssot_chunks.append(_strip_frontmatter_preserve_lines(raw))

    if anchor_path and anchor_path.exists():
        try:
            anchor_data = json.loads(anchor_path.read_text(encoding="utf-8"))
            if isinstance(anchor_data, dict):
                for section_key in ("structured_abstract", "domain_glossary", "global_notation_table", "contributions"):
                    if section_key in anchor_data:
                        _collect_strings_from_json(anchor_data[section_key], ssot_chunks)
        except Exception:
            pass

    ssot_corpus = "\n".join(ssot_chunks)
    return ssot_corpus, explicit_terms


# ---------------------------------------------------------------------------
# ガード 1: 括弧併記の冗長性 (PAREN_REDUNDANCY)
# ---------------------------------------------------------------------------
_JP_EN_PAREN_RE = re.compile(
    r"([一-龥ぁ-んァ-ヶー]{2,})\s*[（(]([A-Za-z][A-Za-z0-9\s\-/,.:]{1,})[)）]"
)
_STANDALONE_EN_PAREN_RE = re.compile(
    r"(?<![A-Za-z0-9])[（(]([A-Za-z][A-Za-z0-9\s\-/,.:]{2,})[)）]"
)
_ACRONYM_RE = re.compile(r"^[A-Z]{2,}[A-Z0-9\-]*$")


def check_parenthetical_redundancy(
    chapter_role: str,
    rel_path: str,
    raw_text: str,
    full_corpus_masked: str,
) -> list[GuardFinding]:
    """日本語+英語の不要な () 併記、単独英語括弧、再利用されない/重複定義された略語括弧を検知する。"""
    findings: list[GuardFinding] = []
    if chapter_role == "abstract":
        return findings

    masked = mask_non_prose(raw_text)
    seen_acronyms_in_doc: set[str] = set()

    for idx, line in enumerate(masked.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("|"):
            continue

        matched_spans: list[tuple[int, int]] = []
        for m in _JP_EN_PAREN_RE.finditer(line):
            matched_spans.append(m.span())
            jp_term = m.group(1)
            en_term = m.group(2).strip()

            if _ACRONYM_RE.match(en_term):
                # 略語が本文全体で括弧外に 1 回以上再利用されているか
                total_occ = len(re.findall(rf"\b{re.escape(en_term)}\b", full_corpus_masked))
                if total_occ >= 2 and en_term not in seen_acronyms_in_doc:
                    seen_acronyms_in_doc.add(en_term)
                    continue
                reason = (
                    f"略語『{en_term}』は既に定義済みまたは本文中で再利用されていません。"
                    if total_occ < 2 or en_term in seen_acronyms_in_doc
                    else ""
                )
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="括弧併記 (PAREN_REDUNDANCY)",
                        file=rel_path,
                        line=idx,
                        message=f"不要な英語略語併記『{jp_term}（{en_term}）』を検出しました。{reason}日本語のみに整理してください。",
                        snippet=stripped[:60],
                    )
                )
            else:
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="括弧併記 (PAREN_REDUNDANCY)",
                        file=rel_path,
                        line=idx,
                        message=f"日本語と英語の不要な括弧併記『{jp_term}（{en_term}）』を検出しました。学術日本語のみへ統一してください。",
                        snippet=stripped[:60],
                    )
                )

        for m in _STANDALONE_EN_PAREN_RE.finditer(line):
            s, e = m.span()
            if any(ms <= s and e <= me for ms, me in matched_spans):
                continue
            en_term = m.group(1).strip()
            # 統計記号 (p < 0.01) やバージョン (v4.1) 等は除外
            if re.match(r"^(?:p\s*[<>=]|n\s*=|v?\d)", en_term, re.IGNORECASE):
                continue
            findings.append(
                GuardFinding(
                    severity="MINOR",
                    category="括弧併記 (PAREN_REDUNDANCY)",
                    file=rel_path,
                    line=idx,
                    message=f"単独の英語括弧補足『（{en_term}）』を検出しました。不要な併記は削除してください。",
                    snippet=stripped[:60],
                )
            )

    return findings


# ---------------------------------------------------------------------------
# ガード 2: 造語・語彙 SSOT 乖離 (TERM_DRIFT)
# ---------------------------------------------------------------------------
_TEKI_COMPOUND_RE = re.compile(r"([一-龥]{2,}的[一-龥ァ-ヶー]{2,})")


def check_coined_terms(
    chapter_role: str,
    rel_path: str,
    raw_text: str,
    ssot_corpus: str,
    explicit_terms: set[str],
    policy: LintPolicy,
) -> list[GuardFinding]:
    """アブストラクト・アンカー未登録の過長漢字複合語および「〜的＋複合語」の造語候補を検知する。"""
    findings: list[GuardFinding] = []
    if chapter_role == "abstract":
        return findings

    long_kanji_re = re.compile(rf"([一-龥]{{{policy.long_kanji_threshold},}})")
    masked = mask_non_prose(raw_text)

    def _is_approved(term: str) -> bool:
        if term in explicit_terms:
            return True
        if ssot_corpus and term in ssot_corpus:
            return True
        return False

    for idx, line in enumerate(masked.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        flagged_in_line: set[str] = set()
        for m in long_kanji_re.finditer(line):
            term = m.group(1)
            if term not in flagged_in_line and not _is_approved(term):
                flagged_in_line.add(term)
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="造語候補 (TERM_DRIFT)",
                        file=rel_path,
                        line=idx,
                        message=f"SSOT（アブストラクト/アンカー）に未登録の過長複合語『{term}』を検出しました。平易な表現へ分解するか用語集へ登録してください。",
                        snippet=stripped[:60],
                    )
                )

        for m in _TEKI_COMPOUND_RE.finditer(line):
            term = m.group(1)
            if any(term in prev or prev in term for prev in flagged_in_line):
                continue
            if not _is_approved(term):
                flagged_in_line.add(term)
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="造語候補 (TERM_DRIFT)",
                        file=rel_path,
                        line=idx,
                        message=f"SSOT に未登録の造語的修飾語『{term}』を検出しました。より平易で標準的な表現への置換を検討してください。",
                        snippet=stripped[:60],
                    )
                )

    return findings


# ---------------------------------------------------------------------------
# ガード 3: 非中立表現・誇張・メタ記述・無根拠断定 (NON_NEUTRAL_CLAIM)
# ---------------------------------------------------------------------------
_NON_NEUTRAL_RULES: list[tuple[str, str, str, str, set[str] | None]] = [
    # (severity, sub_label, pattern, message, target_roles or None)
    (
        "MAJOR",
        "全否定・ゼロ強調",
        r"一切(?:ない|なく|行わ|存在し|含ま|用い)|皆無である|ゼロである|完全に(?:解決|克服|解消|排除)",
        "全否定・ゼロ強調表現（一切〜ない/完全に解決等）は過大主張となるため、対象範囲や限定条件を客観的に記述してください。",
        None,
    ),
    (
        "MAJOR",
        "誇張対比",
        r"凌駕(?:する|して|し)|圧倒的(?:な|に)",
        "『凌駕』『圧倒的』などの優越誇張表現を排し、差異や定量比較を中立的に記述してください。",
        None,
    ),
    (
        "MAJOR",
        "先行研究過小評価",
        r"(?:にとどまる|に過ぎない|に至っていない)",
        "関連研究に対する断定的な過小評価表現（〜にとどまる/〜に至っていない等）を避け、設計方針や対象範囲の違いとして中立的に記述してください。",
        {"related_work"},
    ),
    (
        "MINOR",
        "メタ記述",
        r"完全に\s*1\s*対\s*1\s*で対応|記述方法として|本節では.{0,30}(?:述べる|説明する|論じる)",
        "読めば自明なメタ記述（本節では〜を述べる／1対1対応宣言等）を削除し、内容そのものを簡潔に記述してください。",
        None,
    ),
    (
        "MINOR",
        "考察無根拠断定",
        r"(?:を|によって)(?:解決|解明)した[。．]",
        "考察節での断定的解決表現（〜解決した）は過大主張になりやすいため、実測根拠の範囲で『〜と推察される』『〜を示唆する』等へ調整してください。",
        {"evaluation"},
    ),
]


def check_non_neutral_claims(
    chapter_role: str,
    rel_path: str,
    raw_text: str,
) -> list[GuardFinding]:
    """非中立表現・誇張・メタ記述・無根拠断定を検知する。"""
    findings: list[GuardFinding] = []
    masked = mask_non_prose(raw_text)

    for idx, line in enumerate(masked.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        for sev, sub, pat, msg, roles in _NON_NEUTRAL_RULES:
            if roles is not None and chapter_role not in roles:
                continue
            if re.search(pat, line):
                findings.append(
                    GuardFinding(
                        severity=sev,
                        category=f"非中立・メタ表現 ({sub})",
                        file=rel_path,
                        line=idx,
                        message=f"{msg} (検知パターン: '{pat}')",
                        snippet=stripped[:60],
                    )
                )
    return findings


# ---------------------------------------------------------------------------
# ガード 4: 過剰な表・過大テーブル・冗長構造 (EXCESSIVE_TABLES_AND_STRUCTURE)
# ---------------------------------------------------------------------------
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?\s*$")
_CHAPTER_GUIDE_RE = re.compile(
    r"(?:本論文|本稿)の構成は以下の通り|第[0-9０-９一二三四五六]章では.{0,40}(?:述べ|論じ|説明)"
)


def _extract_markdown_tables(masked_text: str) -> list[tuple[int, int, float]]:
    """
    マスク済みテキストから Markdown テーブルを抽出し、
    (start_line, num_columns, avg_cell_chars) のリストを返す。
    """
    lines = masked_text.splitlines()
    tables: list[tuple[int, int, float]] = []
    i = 0
    while i < len(lines) - 1:
        cur = lines[i].strip()
        nxt = lines[i + 1].strip()
        if "|" in cur and _TABLE_SEP_RE.match(nxt):
            start_line = i + 1
            sep_cells = [c.strip() for c in nxt.strip("|").split("|")]
            num_cols = max(1, len(sep_cells))
            cell_lengths: list[int] = []
            j = i + 2
            while j < len(lines) and "|" in lines[j] and lines[j].strip():
                row_cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                for c in row_cells:
                    cell_lengths.append(len(c))
                j += 1
            avg_len = (sum(cell_lengths) / len(cell_lengths)) if cell_lengths else 0.0
            tables.append((start_line, num_cols, avg_len))
            i = j
            continue
        i += 1
    return tables


def check_excessive_tables_and_structure(
    chapter_role: str,
    rel_path: str,
    raw_text: str,
    max_pages: int,
    policy: LintPolicy,
) -> list[GuardFinding]:
    """章別表数上限超過、過大テーブル、および短ページ論文での構造冗長性を検知する。"""
    findings: list[GuardFinding] = []
    masked = mask_non_prose(raw_text)

    # 1. Markdown テーブル監査
    tables = _extract_markdown_tables(masked)
    limit = policy.table_limits_by_role.get(chapter_role, policy.table_limits_by_role.get("default", 1))
    if len(tables) > limit:
        findings.append(
            GuardFinding(
                severity="MAJOR",
                category="過剰な表 (EXCESSIVE_TABLES)",
                file=rel_path,
                line=tables[limit][0],
                message=(
                    f"章役割 '{chapter_role}' の Markdown 表が上限を超過しています ({len(tables)} > {limit})。"
                    "箇条書きまたはグラフ画像への置換を検討してください。"
                ),
            )
        )

    for start_line, num_cols, avg_len in tables:
        if num_cols >= policy.max_table_columns or avg_len > policy.max_table_avg_cell_chars:
            findings.append(
                GuardFinding(
                    severity="MINOR",
                    category="過大テーブル警告 (WIDE_OR_TEXT_TABLE)",
                    file=rel_path,
                    line=start_line,
                    message=(
                        f"表の列数またはテキスト量過多です（{num_cols}列, 平均セル長 {avg_len:.1f}字）。"
                        "2段組レイアウトでの溢れ・文字化けを防ぐため、1段組小表・箇条書き・グラフへの分割を検討してください。"
                    ),
                )
            )

    # 2. 短ページ制約下（max_pages <= 6）の構造冗長性
    if max_pages <= policy.compact_page_threshold and chapter_role == "introduction":
        for idx, line in enumerate(masked.splitlines(), start=1):
            stripped = line.strip()
            if re.match(r"^#{2,}\s+", stripped):
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="構成冗長性 (COMPACT_STRUCTURE)",
                        file=rel_path,
                        line=idx,
                        message="6ページ以下の論文の『はじめに』章では subsection（##）を設けず連続段落で記述することを推奨します。",
                        snippet=stripped[:60],
                    )
                )
            elif _CHAPTER_GUIDE_RE.search(stripped):
                findings.append(
                    GuardFinding(
                        severity="MINOR",
                        category="構成冗長性 (COMPACT_STRUCTURE)",
                        file=rel_path,
                        line=idx,
                        message="6ページ以下の論文では『本論文の構成は以下の通り〜』といった章立て案内は省略可能です。",
                        snippet=stripped[:60],
                    )
                )

    return findings


def run_all_guards(
    *,
    phase: str,
    chapter_role: str,
    rel_path: str,
    raw_text: str,
    full_corpus_masked: str,
    ssot_corpus: str,
    explicit_terms: set[str],
    max_pages: int,
    policy: LintPolicy,
) -> list[GuardFinding]:
    """strict フェーズのみ 4 大決定論的ガードを一括実行する。"""
    if str(phase).lower().strip() != "strict":
        return []

    results: list[GuardFinding] = []
    results.extend(check_parenthetical_redundancy(chapter_role, rel_path, raw_text, full_corpus_masked))
    results.extend(check_coined_terms(chapter_role, rel_path, raw_text, ssot_corpus, explicit_terms, policy))
    results.extend(check_non_neutral_claims(chapter_role, rel_path, raw_text))
    results.extend(check_excessive_tables_and_structure(chapter_role, rel_path, raw_text, max_pages, policy))
    return results
