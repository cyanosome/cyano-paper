---
name: academic-paper-survey
description: >-
  OpenAlex / Crossref / Semantic Scholar / arXiv を横断した実在文献調査、2段階ステージング（bib/candidates.bib -> bib/references.bib）、4軸差分マトリクス抽出、および引用ハルシネーション0%の第1章（背景・目的）・第2章（関連研究）の論拠構築に使用する。
---

# academic-paper-survey スキル定義書

## 概要
`academic-paper-survey` スキルは、外部の**論文調査基盤（Google Drive + Zotero）**と連携し、エクスポートされた検証済み BibTeX（`bib/verified_references.bib`）および調査ノート（`context/survey_notes/*.md` 等）を Read-Only で取り込み、Track A 原稿の `[CITE_SLOT]` / `[SURVEY_SLOT]` へ遅延注入するための適合マッピングを行うワークフローを提供します。
（※外部調査基盤が未接続の場合のみ、既存の `literature_*` MCP ツール群をフォールバックとして利用します。本システム側で独自の PDF 管理やサーベイカード DB を重複構築することは禁止します。）

## 対象ロール
- **Survey & Citation Specialist** (`survey_specialist`) — Stage 1（外部検索・検証・`bib/candidates.bib` へのステージング）を担当
- **Lead Architect / Area Chair** (`area_chair`) — Stage 2（承認済み候補の `bib/references.bib` への昇格 `literature_promote_candidates`）を担当

## 利用可能な MCP ツール
- `literature_search_for_chapters`: 第1・2章のテーマ別（`ch1_defensive_choice`, `ch1_search_friction_asymmetry`, `ch1_higher_ed_advising`, `ch2_course_recommendation`, `ch2_hybrid_graphrag_rrf`, `ch2_explainable_ai`）に OpenAlex / Crossref / Semantic Scholar / arXiv とローカルキャッシュを横断検索
- `literature_resolve_bibtex`: `paper_id` / DOI / arXiv ID から実在性を検証し、DOI Content Negotiation 等で決定論的 BibTeX を生成
- `literature_stage_candidate`: [Stage 1] 検証済み文献を `bib/candidates.bib` にステージング保存（`references.bib` は直接変更しない）
- `literature_list_candidates`: `bib/candidates.bib` のステージング一覧と昇格状態を確認
- `literature_promote_candidates`: [Stage 2 / Area Chair 専用] 承認された候補キーを重複検査付きで `bib/references.bib` へ昇格
- `literature_build_chapter_evidence_pack`: 第1・2章執筆用の原文アブストラクト付き Verbatim Evidence Pack (`EV-001`...) を生成
- `novelty_search_candidates` / `novelty_assess_threats` / `novelty_generate_triage_report`: 敵対的新規性監査（Novelty Radar）
- `bibtex_search_citations` / `bibtex_get_citation` / `bibtex_validate_citations_in_text` / `bibtex_list_citations`: 現在の Citation Mode に応じたローカル BibTeX の検索・実在突合
- `bibtex_get_citation_mode` / `bibtex_set_citation_mode` / `bibtex_generate_citation_report`: Citation Mode (`llm_assisted` / `verified_only`) の確認・切替（Area Chair 専用）、および引用文脈監査レポート生成

## Citation Mode ガバナンス (Verified-Only Agent Mode)
1. **作業前チェック**: `bibtex_get_citation_mode` で現在のモードを確認する。
2. **`llm_assisted` モード**: 日常の探索執筆用。`bib/candidates.bib` へのステージングおよび `bib/references.bib` への昇格・引用が可能。
3. **`verified_only` モード（Verified-Only Mode）**: **人間が承認した `bib/verified_references.bib` のみ** を引用許可ソースとする。新規外部文献の昇格・未承認文献の引用は厳禁。人間による裏取りには `bibtex_generate_citation_report`（および人間専用 CLI `scripts/verify_citations.py`）を利用する。

## 実行ワークフロー（2段階ステージング & 引用ハルシネーション0%）

### Step 1: 章・論点別の学術文献探索
1. 第1章の背景主張（防衛的選択＝選択過負荷・損失回避、探索摩擦＝情報採餌・認知負荷）および第2章の比較カテゴリごとに `literature_search_for_chapters` を実行する。
2. 同時に `novelty_assess_threats` で競合先行研究（Tier 1 / Tier 2）を確認し、過大主張を回避する。

### Step 2: 検証済み候補のステージング (Stage 1 -> Stage 2)
1. 有望な文献の `paper_id` または `doi` を `literature_stage_candidate(identifier=..., target_chapter="ch1"|"ch2", rationale=...)` に渡し、`bib/candidates.bib` にステージングする。
2. ステージング一覧を `literature_list_candidates` で提示し、人間または Area Chair の承認後に `literature_promote_candidates` で `bib/references.bib` へ昇格させる。
3. **絶対原則**: `bib/references.bib` に昇格済みのキーのみ本文中で `[@citation_key]` として使用する。

### Step 3: 原文パッセージ固定と第1・2章ドラフト合成
1. `literature_build_chapter_evidence_pack` を呼び出し、各文献の原文 Abstract / TLDR と `citation_key` を束縛（`EV-001` 等）する。
2. 第1章では、主観的な問題提起を排し、行動経済学・情報探索理論・高等教育研究の引用根拠を伴う「背景 $\to$ 構造的摩擦 $\to$ 提案メディアの必然性」を展開する。
3. 第2章では、4軸差分マトリクスを構築し、カタログ列挙を避けて各カテゴリの未解決制約（Axis 4）を提案手法がいかに克服するかを常体（「である調」）で論述する。
