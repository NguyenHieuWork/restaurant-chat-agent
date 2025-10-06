# セットアップとローカル環境

## DynamoDB ローカル開発環境のセットアップ

このプロジェクトでは、Docker Composeを使用してDynamoDBをローカルで実行します。

### DynamoDB Localの起動

```bash
docker compose -f docker-compose.local.yml up -d
```

このコマンドは以下を実行します：
1. DynamoDB Localをポート8000で起動
2. DynamoDB Admin GUIをポート8001で起動
3. `ai_call_stores`テーブルが存在しない場合は自動作成
4. 初期テストデータ（3件の店舗レコード）を投入

### サービスへのアクセス

- **DynamoDB Local**: http://localhost:8000
- **DynamoDB Admin GUI**: http://localhost:8001

### サービスの停止

```bash
docker compose -f docker-compose.local.yml down
```

### プロジェクト構成

- `docker-compose.local.yml` - Docker Compose設定ファイル
- `scripts/setup-dynamodb.sh` - 自動テーブル作成・データ投入スクリプト
- `scripts/table-definition.json` - DynamoDBテーブルスキーマ定義
- `scripts/seed-data.json` - 初期テストデータ
- `data/` - DynamoDBローカルデータ永続化ディレクトリ

### 注意事項

- セットアップスクリプトはテーブルの存在を確認してから作成します（冗等性）
- データは`./data`ディレクトリに永続化されます
- AWSクレデンシャルはローカル開発用にダミー値が設定されています

## Slack通知機能の設定（暫定・テスト用）

**注意**: この機能は音声認識テスト用の暫定実装です。将来削除される可能性があります。

### Slack Webhook URLの取得

1. Slack Workspaceで[Incoming Webhooks](https://api.slack.com/messaging/webhooks)を有効化
2. 通知先チャンネルを選択してWebhook URLを生成
3. 生成されたWebhook URLをコピー

### 環境変数の設定

`.env`ファイルに以下を追加：

```bash
# Slack通知設定（暫定・テスト用）
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxx/xxx/xxx
SLACK_CHANNEL_NAME=#test-ai-call-orders  # オプション：チャンネル名を指定可能
```

### 動作確認

1. テスト通話を実施
2. 注文を確定させる
3. Slackチャンネルに通知が届くことを確認

### 通知内容

注文確定時に以下の情報が通知されます：
- セッションID
- 店舗名
- 発信番号
- 受取時間
- 注文内容（商品名、数量、オプション）
- 合計金額

