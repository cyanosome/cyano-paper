# ==========================================
# Stage 1: Builder (ダウンロード・検証・展開専用)
# ==========================================
FROM ubuntu:24.04 AS builder

ARG DEBIAN_FRONTEND=noninteractive
ARG PANDOC_VERSION=3.1.11.1 
ARG PANDOC_SHA256="ab0ac0aa1c3f9b23243d14e43023e06cbce51a52420aba17d27bd0d9c28f73ac"
ARG CROSSREF_VERSION=v0.3.17.1
ARG CROSSREF_SHA256="52a21ef8945e664e7ccfea5f40268db3e3ddee4e7ce1f47f24716fea37c2410e"

RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    ca-certificates \
    tar \
    xz-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp/build

# Pandoc .deb の取得、ハッシュ検証、バイナリ抽出
RUN wget -q -O pandoc.deb "https://github.com/jgm/pandoc/releases/download/${PANDOC_VERSION}/pandoc-${PANDOC_VERSION}-1-amd64.deb" \
    && echo "${PANDOC_SHA256}  pandoc.deb" | sha256sum --check - \
    && dpkg-deb -x pandoc.deb /tmp/pandoc-extracted

# pandoc-crossref の取得、ハッシュ検証、安全な展開
RUN wget -q -O crossref.tar.xz "https://github.com/lierdakil/pandoc-crossref/releases/download/${CROSSREF_VERSION}/pandoc-crossref-Linux.tar.xz" \
    && echo "${CROSSREF_SHA256}  crossref.tar.xz" | sha256sum --check - \
    && tar --no-same-owner --no-same-permissions -xf crossref.tar.xz

# ==========================================
# Stage 2: Runtime (最小権限・最小構成の実行環境 + TeX Live 日本語組版)
# ==========================================
FROM ubuntu:24.04 AS runtime

ARG DEBIAN_FRONTEND=noninteractive

# ランタイムにはフォントおよび TeX Live 日本語パッケージ・Pythonをインストール
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-ipaexfont \
    fonts-noto-cjk \
    texlive-lang-japanese \
    texlive-latex-recommended \
    texlive-latex-extra \
    texlive-fonts-recommended \
    latexmk \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Builderステージからバイナリのみを root:root (0755) 権限で明示的に配置
COPY --from=builder --chown=root:root --chmod=0755 /tmp/pandoc-extracted/usr/bin/pandoc /usr/local/bin/pandoc
COPY --from=builder --chown=root:root --chmod=0755 /tmp/build/pandoc-crossref /usr/local/bin/pandoc-crossref

# エントリポイントの配置（権限と所有者を固定）
COPY --chown=root:root --chmod=0755 infra/docker/pandoc/entrypoint.sh /usr/local/bin/entrypoint.sh

# 作業ディレクトリの作成と非rootユーザー（ubuntu: UID 1000）への権限委譲
RUN mkdir -p /workspace && chown 1000:1000 /workspace
WORKDIR /workspace

# 特権の放棄：非rootユーザー（UID 1000）で実行
USER 1000:1000

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["build"]
