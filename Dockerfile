# マルチステージビルド - ビルダーステージ
FROM python:3.13-slim AS builder

# 作業ディレクトリの設定
WORKDIR /app

# 依存関係ファイルのコピー
COPY requirements.txt .

# Python依存関係のインストール（ビルドステージ）
RUN pip install --user --no-cache-dir -r requirements.txt

# ランタイムステージ
FROM python:3.13-slim

# 作業ディレクトリの設定
WORKDIR /app

# 非rootユーザーの作成
RUN useradd -m -u 1000 agent

# ビルドステージから依存関係をコピー（agentユーザーのホームディレクトリへ）
COPY --from=builder --chown=agent:agent /root/.local /home/agent/.local

# PATHの更新
ENV PATH=/home/agent/.local/bin:$PATH

# アプリケーションコードのコピー
COPY main.py .
COPY app/ ./app/
COPY demo_data/ ./demo_data/

# Google認証情報用のディレクトリ作成
RUN mkdir -p /app/.secret && chown -R agent:agent /app

# agentユーザーに切り替え
USER agent

# 環境変数の設定
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# ヘルスチェック用のポート
EXPOSE 8080

ENTRYPOINT ["python", "main.py"]
CMD ["start"]
