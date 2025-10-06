# データベース

## DynamoDB設計

### テーブル構成

#### 1. ai_call_stores テーブル

店舗情報を管理するテーブル

| 属性名 | 型 | 説明 | キー |
|--------|-----|------|------|
| auth_store_id | Number | 拠点店舗ID | PK |
| called_phone_number | String | 着信番号 | GSI-PK |
| forwarding_phone_number | String | 転送電話番号 | - |
| cooking_time | Number | 調理時間（分） | - |
| takeout_start_days_offset | Number | テイクアウト開始日オフセット | - |
| takeout_end_days_offset | Number | テイクアウト終了日オフセット | - |
| store_name | String | 店舗名 | - |
| store_name_kana | String | 店舗名カナ | - |
| store_state | String | 店舗状態 | - |
| created_at | String | 作成時刻（ISO8601形式） | - |

**インデックス:**
- **Primary Key**: auth_store_id
- **GSI**: called_phone_number-index - 着信番号で店舗を検索

**アクセスパターン:**

1. **店舗情報の取得**
   - キー: auth_store_id
   - 操作: GetItem
   - 用途: 店舗IDから店舗詳細情報を取得

2. **着信番号から店舗検索**
   - インデックス: called_phone_number-index
   - キー: called_phone_number
   - 操作: Query
   - 用途: 着信があった際に対応する店舗を特定

#### 2. ai_call_sessions テーブル

セッション情報を管理するテーブル

| 属性名 | 型 | 説明 | キー |
|--------|-----|------|------|
| session_id | String | 通話識別子（UUID形式） | PK |
| auth_store_id | Number | 店舗ID | GSI1-PK |
| caller_phone_number | String | 発信番号 | GSI2-PK |
| created_at | String | 作成時刻（ISO8601形式） | GSI1-SK, GSI2-SK |
| phone_time_seconds | Number | 電話秒数 | - |
| recording_data_url | String | 録音音声データのURL（将来実装用） | - |
| conversation_state | String | 会話の最終状態 | - |
| external_data | Map | LiveKit等の外部システム情報 | - |
| customer_name | String | 注文者名（カタカナ） | - |
| updated_at | String | 更新時刻（ISO8601形式） | - |

**インデックス:**
- **Primary Key**: session_id
- **GSI1**: auth_store_id (PK), created_at (SK) - 店舗ごとのセッション一覧取得用
- **GSI2**: caller_phone_number (PK), created_at (SK) - 発信者番号でのセッション検索用

**conversation_stateの値:**
- `ORDER_COMPLETED` - 注文が正常に完了
- `CONVERSATION_COMPLETED` - 会話完了（注文なし）
- `TRANSFERRED` - 店舗へ電話転送
- `INACTIVITY_TIMEOUT` - 無活動タイムアウト
- `GLOBAL_TIMEOUT` - グローバルタイムアウト
- `SYSTEM_ERROR` - システムエラー
- `USER_DISCONNECTED` - ユーザーが切断
- `CANCELLED` - その他のキャンセル
- `UNKNOWN` - 不明
- `COMPLETED` - 旧：注文完了（後方互換性のため残す）
- `FAILED` - 旧：失敗（後方互換性のため残す）

**アクセスパターン:**

1. **セッション情報の取得**
   - キー: session_id
   - 操作: GetItem
   - 用途: 通話詳細情報の表示

2. **店舗ごとのセッション一覧取得**
   - インデックス: GSI1
   - キー: auth_store_id, created_at（降順）
   - 操作: Query
   - 用途: 店舗管理画面でのセッション一覧表示

3. **発信者番号によるセッション検索**
   - インデックス: GSI2
   - キー: caller_phone_number, created_at（降順）
   - 操作: Query
   - 用途: 顧客履歴の確認

4. **新規セッション作成**
   - 操作: PutItem
   - 用途: 通話開始時のセッション作成

5. **会話状態の更新**
   - 操作: UpdateItem
   - 用途: 通話終了時の最終状態記録

##### external_dataの構造

LiveKit等の外部システム情報を格納するMap型フィールド：

```json
{
  "livekit": {
    "session_id": "string",      // LiveKitのセッションID
    "room_name": "string",       // LiveKitのルーム名
    "participant_id": "string",  // 参加者ID
    "sip_trunk_id": "string",    // SIPトランクID
    "call_id": "string"          // LiveKit内の通話ID
  }
}
```

#### 3. ai_call_conversations テーブル

会話履歴を管理するテーブル

| 属性名 | 型 | 説明 | キー |
|--------|-----|------|------|
| session_id | String | 通話識別子 | PK |
| timestamp | String | 発話時刻（ISO8601形式） | SK |
| speaker_type | String | 発話者種別（ai/customer） | - |
| transcript | String | 発話内容テキスト | - |

**インデックス:**
- **Primary Key**: session_id (PK), timestamp (SK)

**アクセスパターン:**

1. **会話履歴の時系列取得**
   - キー: session_id, timestamp（昇順）
   - 操作: Query
   - 用途: 通話内容の再生・確認

2. **会話履歴の追加**
   - 操作: PutItem
   - 用途: リアルタイムでの発話内容の保存

3. **特定時間範囲の会話取得**
   - キー: session_id, timestamp（範囲指定）
   - 操作: Query with KeyConditionExpression
   - 用途: 部分的な会話内容の取得

### 設計の特徴

1. **スケーラビリティ**
   - session_idをUUID形式にすることで、ホットパーティションを回避
   - GSIを活用した効率的なクエリ
   - 3つのテーブルに分散することで、各テーブルの負荷を適切に管理

2. **パフォーマンス**
   - 会話履歴はtimestampをソートキーとすることで時系列順に効率的に取得
   - GSIにより店舗や発信者番号での検索も高速
   - 店舗情報は着信番号によるGSIで即座に検索可能

3. **拡張性**
   - external_dataをMap型にすることで、LiveKit等の外部システム情報を柔軟に格納
   - 新しい外部システムが追加されても、スキーマ変更なしで対応可能
   - 必要に応じてGSIを追加可能（最大20個まで）

4. **外部システムとの連携**
   - LiveKitのセッション情報を保持し、録音データとの紐付けが可能
   - 店舗情報は着信番号から直接検索でき、通話開始時の処理を高速化

5. **データの整合性**
   - 店舗情報（ai_call_stores）とセッション情報（ai_call_sessions）を分離
   - auth_store_idを共通キーとして関連付け
   - 着信番号（called_phone_number）は店舗側、発信番号（caller_phone_number）はセッション側で管理
