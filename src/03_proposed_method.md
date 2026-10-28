# 提案手法

現行シラバスは個別科目の「点」の情報にとどまり，科目間のつながりの把握には探索摩擦が伴う．本研究では，公開シラバスと履修系統図を統合した知識グラフを構築し，LLM対話を通じ根拠付きで履修順序を導出する手法を提案する．核心は**「意味近傍探索と構造制約検証の分離」**にある．

## 3.1 履修知識の2層データモデル

シラバス記述と系統図を統合した知識グラフ $G$ を @eq:graph_def のとおり定義する．

$$
G = (C, E_{\text{pre}} \cup E_{\text{rel}})
$${#eq:graph_def}

ここで $C = \{c_1, \dots, c_N\}$ は全 $N$ 科目のノード集合である．有向エッジ $E_{\text{pre}} \subseteq C \times C$ は前提関係を表し，$(c_i, c_j) \in E_{\text{pre}}$ は $c_i$ の履修に $c_j$ の修得を要することを示す[@pan_prerequisite_2017]．$E_{\text{rel}} \subseteq C \times C$ はトピックに基づく関連エッジ集合である．提案手法は $G$ を2層モデルとして管理する．

1. **第1層（正本・意味表現層）**：各科目 $c_i$ の属性と埋め込みをPostgreSQL（`pgvector`）で管理する[@noauthor_pgvectorpgvector_2026]．
2. **第2層（トポロジー層）**：エッジ $E_{\text{pre}}, E_{\text{rel}}$ をNeo4j上に射影し[@noauthor_vector_nodate]，前提木とトピックを高速探索する．

## 3.2 2-Phase ハイブリッド探索アルゴリズム

提案手法は，意味的シード特定（Phase 1）とトポロジー展開・統合（Phase 2）の 2-Phase ハイブリッド探索を採用する[@granata_ragear_2026]．

### Phase 1: 意味的シード科目探索
入力クエリ $q$ と科目 $c_i$ のシラバス記述の $d$ 次元L2正規化埋め込みを $\mathbf{v}(x) \in \mathbb{R}^d$ とする．適合度 $\text{sim}(q, c_i)$ は @eq:cos_sim で算出される．

$$
\text{sim}(q, c_i) = \mathbf{v}(q)^{\top} \mathbf{v}(c_i)
$${#eq:cos_sim}

HNSW索引[@aumuller_ann-benchmarks_2018]により上位 $K$ 件を起点科目集合 $C_{\text{seed}} \subset C$（$|C_{\text{seed}}| = K$）として抽出する．

### Phase 2: トポロジートラバースと順位統合
Phase 2 では $C_{\text{seed}}$ 上位 $m$ 件（$m \le K$）を起点とし，知識グラフ $G$ 上で最大ホップ数 $h \in \mathbb{N}$ の範囲内で3方向へ探索する．

1. **前提展開**：目標科目 $c_{\text{target}} \in C_{\text{seed}}$ から $E_{\text{pre}}$ を辿り，有効履修順序パス $P(c_{\text{target}})$ を @eq:valid_path のとおり導出する．

$$
P(c_{\text{target}}) = (p_1, p_2, \dots, p_L = c_{\text{target}}), \quad \forall l \in \{2, \dots, L\}, (p_l, p_{l-1}) \in E_{\text{pre}}
$${#eq:valid_path}

2. **後続展開**：起点科目を前提とする後続科目を $E_{\text{pre}}$ の逆方向へ探索する．
3. **関連展開**：共通トピックを持つ科目を $E_{\text{rel}}$ から抽出する．

最後に，意味的順位 $R_{\text{vec}}$ と構造展開順位 $\mathcal{R}_{\text{graph}}$ を @eq:rrf_score の Reciprocal Rank Fusion（RRF，定数 $k_{\text{rrf}} = 60$）で統合する．

$$
\text{Score}_{\text{RRF}}(c_i) = \sum_{R \in \{R_{\text{vec}}\} \cup \mathcal{R}_{\text{graph}}} \frac{1}{k_{\text{rrf}} + \text{rank}_R(c_i)}
$${#eq:rrf_score}

同点時は科目コード昇順とし，$h=3$ 制限で実時間応答を達成する．

## 3.3 決定論的根拠生成とLLM対話エージェントによる出典検証

架空科目の捏造を防ぐため[@abu-rasheed_knowledge_2024; @li_locally_2026]，3段階の根拠付け機構を導入する[@lim_why_2009]．

1. **決定論的根拠生成**：探索エッジ列から根拠文を合成し，LLMの自由推測を排する．
2. **デュアルルート制御**：自律探索 `mcp` と意図解析 `static` を備え，主観質問は拒絶し客観探索へ誘導する．
3. **事後DB照合による出典検証**：LLM出力を正本DBと突合し，実在科目のみ出典カード（`sources`）化，未登録は未検証（`unverified_codes`）に分離する．
