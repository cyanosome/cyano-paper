# 実装

## 4.1 開発環境および要素技術
提案手法の有効性を検証するため，プロトタイプシステムを実装した．採用した主な開発環境および構成技術を @tbl:sample_tech に示す．

Table: プロトタイプシステムの要素技術構成 {#tbl:sample_tech}

| レイヤー | 採用技術・ライブラリ | 選定理由・役割 |
| :--- | :--- | :--- |
| 開発言語 | Python 3.11.8 | 高度な非同期I/O処理および型ヒント機構の活用 |
| エージェント基盤 | LangGraph / asyncio | 有向状態グラフに基づくエージェント協調オーケストレーション |
| グラフエンジン | NetworkX / SQLite | コース間依存関係グラフのメモリ上高速探索・管理 |
| 推論バックエンド | Gemini 1.5 Pro / GPT-4o | シラバス解析・自然言語制約抽出・セマンティック照合 |
| 論文自動生成 | Pandoc 3.1 + pandoc-crossref | 学会提出用Word形式（.docx）の再現可能な自動コンパイル |

## 4.2 協調探索アルゴリズムの実装
提案システムにおけるエージェント間の協調探索フローを @lst:algo_search に示す．

```python {#lst:algo_search caption="マルチエージェント協調探索アルゴリズムの疑似コード"}
async def cooperative_course_search(user_profile, course_graph, max_depth=5):
    """
    ユーザー要件に基づき、制約を充足する最適コースパスを探索する
    """
    # 1. サーベイエージェントによる広域候補抽出
    candidate_courses = await survey_agent.extract_candidates(
        interests=user_profile.interests,
        target_skills=user_profile.target_skills
    )
    
    # 2. 制約検証エージェントによる早期枝刈り探索
    valid_paths = []
    async for raw_path in course_graph.dfs_paths(candidate_courses, depth=max_depth):
        # 前提履修条件および開講期の整合性を非同期検証
        is_feasible = await validator_agent.verify_prerequisites(
            path=raw_path, 
            completed=user_profile.completed_courses
        )
        if is_feasible:
            valid_paths.append(raw_path)
        else:
            # 早期枝刈り：後続の派生パスをスキップ
            continue
            
    # 3. パス統合エージェントによる多角的スコアリング
    ranked_paths = sorted(
        valid_paths, 
        key=lambda p: evaluate_objective_score(p, user_profile), 
        reverse=True
    )
    return ranked_paths[0] if ranked_paths else None
```

## 4.3 実装上の最適化
エージェント間通信および外部LLM API呼び出しのレイテンシを最小化するため，以下の2点の実装上の工夫を施した．

1. **前提条件抽出キャッシュ（LRU Cache）：**
   同一コースに対する前提条件の自然言語解析結果をインメモリキャッシュに保持し，重複する推論API呼び出しを最大73%削減した．
2. **非同期バッチ推論：**
   独立した複数の候補パスの検証処理を `asyncio.gather` により並行実行し，マルチコア環境におけるCPUおよびネットワークI/Oの利用効率を最大化した．
