# 飲食店電話注文受付エージェント

LiveKit Agentsを使用した飲食店の電話注文受付システムです。

## アーキテクチャ

このシステムはマルチエージェントアーキテクチャを採用しており、将来の拡張性を考慮した設計になっています。

- **RouterAgent**: 初期振り分けエージェント
- **PhoneOrderAgent**: テイクアウト注文受付エージェント

## 機能

- 日本語での自然な会話による注文受付
- 受取日時の検証（営業時間、調理時間考慮）
- 商品・オプションの注文解析
- エラーハンドリングとリトライ機能
- 状態管理による会話フロー制御
- 店舗への電話転送機能
- 会話履歴のDynamoDB保存

## セットアップ

1. 依存関係のインストール
```bash
uv sync
. .venv/bin/activate
```

2. 環境変数の設定

`.env`ファイルをプロジェクトルートに作成し、以下の環境変数を設定してください：

```bash
# Deepgram API（必須）
DEEPGRAM_API_KEY=your-deepgram-api-key

# Google Cloud TTS用（必須）
GOOGLE_APPLICATION_CREDENTIALS=/path/to/your/google-credentials.json

# LiveKit設定（必須）
LIVEKIT_URL=your-livekit-url
LIVEKIT_API_KEY=your-livekit-api-key
LIVEKIT_API_SECRET=your-livekit-api-secret

# AWS設定
AWS_REGION=ap-northeast-1  # デフォルト: ap-northeast-1
DYNAMODB_TABLE_STORES=ai_call_stores  # デフォルト: ai_call_stores
DYNAMODB_TABLE_SESSIONS=ai_call_sessions  # デフォルト: ai_call_sessions
DYNAMODB_TABLE_CONVERSATIONS=ai_call_conversations  # デフォルト: ai_call_conversations

# Slack通知設定（暫定・テスト用）
# 注意：この機能は音声認識テスト用の暫定実装です。将来削除される可能性があります。
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxx/xxx/xxx  # オプション
SLACK_CHANNEL_NAME=#test-ai-call-orders  # オプション
```

3. エージェントの起動
```bash
uv run main.py console
```

## ドキュメント

プロジェクトの詳細なドキュメントは`docs/`ディレクトリに整理されています：

- **アーキテクチャ決定記録** (`docs/adr/`): システム設計の意思決定
- **業務知識** (`docs/knowledge/`): ディレクトリ構造、会話フロー、ビジネスロジック
- **開発ルール** (`docs/rules/`): 開発ガイドライン、コーディング規約
- **手順書** (`docs/procedure/`): セットアップ手順
- **テストシナリオ** (`docs/test/e2e/`): E2Eテストケース

## 本番環境デプロイ

### Docker

```bash
docker build -t restaurant-phone-agent .
docker run -e DEEPGRAM_API_KEY=$DEEPGRAM_API_KEY ... restaurant-phone-agent
```

### 環境変数

本番環境では以下の環境変数が必要です：

- `DEEPGRAM_API_KEY`: Deepgram APIキー(必須)
- `LIVEKIT_API_KEY`: LiveKit APIキー（必須）
- `LIVEKIT_API_SECRET`: LiveKit APIシークレット（必須）
- `LIVEKIT_URL`: LiveKitサーバーURL（必須）
- `GOOGLE_APPLICATION_CREDENTIALS`: コンテナ内のGoogle認証JSONファイルパス（通常は`/app/.secret/google-credentials.json`）
- `AWS_REGION`: AWSリージョン（オプション、デフォルト: ap-northeast-1）
- `DYNAMODB_TABLE_STORES`: 店舗情報テーブル名（オプション、デフォルト: ai_call_stores）
- `DYNAMODB_TABLE_SESSIONS`: セッションテーブル名（オプション、デフォルト: ai_call_sessions）
- `DYNAMODB_TABLE_CONVERSATIONS`: 会話履歴テーブル名（オプション、デフォルト: ai_call_conversations）
- `SLACK_WEBHOOK_URL`: Slack Incoming Webhook URL（オプション、暫定・テスト用）
- `SLACK_CHANNEL_NAME`: Slack通知先チャンネル名（オプション、暫定・テスト用）

**注意**: Slack通知機能は音声認識テスト用の暫定実装です。この機能は将来削除される可能性があります。

### Google認証情報のマウント

Google Cloud認証JSONファイルは、ボリュームマウントで提供する必要があります：
```bash
-v /path/to/your/google-credentials.json:/app/.secret/google-credentials.json:ro
```
