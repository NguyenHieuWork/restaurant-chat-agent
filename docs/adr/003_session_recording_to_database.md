# ADR-003: 会話セッションのデータベース記録

## ステータス
承認済み（実装完了）

## コンテキスト
電話注文受付AIエージェントの通話セッションデータをデータベースに記録する必要がある。通話終了後に、発信者情報、通話時間、会話履歴などの情報を永続化し、後から参照・分析できるようにする。

## 決定事項

### 1. データモデル設計

#### ConversationState Enum
会話の最終状態を定義する。詳細な終了理由を記録できるように拡張する。

```python
from enum import Enum

class ConversationState(str, Enum):
    # 正常終了
    ORDER_COMPLETED = "ORDER_COMPLETED"  # 注文が正常に完了
    CONVERSATION_COMPLETED = "CONVERSATION_COMPLETED"  # 会話完了（注文なし）
    TRANSFERRED = "TRANSFERRED"  # 店舗へ電話転送
    
    # タイムアウト終了
    INACTIVITY_TIMEOUT = "INACTIVITY_TIMEOUT"  # 無活動タイムアウト
    GLOBAL_TIMEOUT = "GLOBAL_TIMEOUT"  # グローバルタイムアウト
    
    # エラー終了
    SYSTEM_ERROR = "SYSTEM_ERROR"  # システムエラー
    USER_DISCONNECTED = "USER_DISCONNECTED"  # ユーザーが切断
    
    # その他
    CANCELLED = "CANCELLED"  # その他のキャンセル
    UNKNOWN = "UNKNOWN"  # 不明
    
    # 後方互換性のため残す（非推奨）
    COMPLETED = "COMPLETED"  # 旧：注文完了
    FAILED = "FAILED"  # 旧：失敗
```

#### TerminationReason Enum（内部処理用）
セッション終了理由を内部で管理するためのEnum。

```python
class TerminationReason(Enum):
    """内部処理用：セッション終了理由"""
    
    # 正常終了
    ORDER_COMPLETED = "order_completed"
    CONVERSATION_COMPLETED = "conversation_completed" 
    TRANSFER = "transfer"
    
    # タイムアウト終了
    INACTIVITY_TIMEOUT = "inactivity_timeout"
    GLOBAL_TIMEOUT = "global_timeout"
    
    # エラー終了
    ERROR = "error"
    USER_DISCONNECTED = "user_disconnected"
    
    # 不明
    UNKNOWN = "unknown"
```

#### SpeakerType Enum
発話者種別を定義する。

```python
class SpeakerType(str, Enum):
    AI = "ai"  # AIエージェント
    CUSTOMER = "customer"  # 顧客
```

#### CallSessionモデル
ai_call_sessionsテーブルに対応するモデル。

```python
from typing import Dict, Any

@dataclass
class CallSession:
    session_id: str  # 通話識別子（UUID形式）
    auth_store_id: int  # 店舗ID（店舗の電話番号はここから特定可能）
    caller_phone_number: str  # 発信番号
    created_at: str  # 作成時刻（ISO8601形式）
    phone_time_seconds: int  # 電話秒数
    conversation_state: ConversationState  # 会話の最終状態
    external_data: Dict[str, Any]  # LiveKit等の外部システム情報
    updated_at: str  # 更新時刻（ISO8601形式）
    recording_data_url: Optional[str] = None  # 録音音声データのURL（将来実装用）
```

#### ConversationHistoryモデル
ai_call_conversationsテーブルに対応するモデル。

```python
@dataclass
class ConversationHistory:
    session_id: str  # 通話識別子
    timestamp: str  # 発話時刻（ISO8601形式）
    speaker_type: SpeakerType  # 発話者種別
    transcript: str  # 発話内容テキスト
```

#### ExternalDataモデル
external_dataフィールドの構造を定義。

```python
@dataclass
class LiveKitData:
    session_id: str  # LiveKitのセッションID
    room_name: str  # LiveKitのルーム名
    participant_id: str  # 参加者ID

@dataclass
class ExternalData:
    livekit: LiveKitData
```

### 2. リポジトリパターンの実装

#### インターフェース定義
```python
from abc import ABC, abstractmethod

class CallSessionRepository(ABC):
    @abstractmethod
    async def save_session(self, session: CallSession) -> None:
        pass
    
    @abstractmethod
    async def get_session(self, session_id: str) -> Optional[CallSession]:
        pass
    
    @abstractmethod
    async def save_conversation_history(self, history: ConversationHistory) -> None:
        pass
    
    @abstractmethod
    async def get_conversation_histories(self, session_id: str) -> list[ConversationHistory]:
        pass
    
    # 注: get_sessions_by_store, get_sessions_by_caller は
    # 現在のスコープでは使用しないため実装しない
```

#### DynamoDB実装
```python
class DynamoDBCallSessionRepository(CallSessionRepository):
    def __init__(self, dynamo_client: DynamoClient):
        self.dynamo_client = dynamo_client
        self.sessions_table = "ai_call_sessions"
        self.conversations_table = "ai_call_conversations"
```

### 3. テーブル設計

データベース設計は`docs/knowledge/database.md`に従う。

#### ai_call_sessionsテーブル
- パーティションキー: session_id (String)
- GSI1: auth_store_id (PK), created_at (SK) - 店舗ごとのセッション一覧取得用（将来実装）
- GSI2: caller_phone_number (PK), created_at (SK) - 発信者番号でのセッション検索用（将来実装）

#### ai_call_conversationsテーブル
- パーティションキー: session_id (String)
- ソートキー: timestamp (String)

### 4. セッション記録のタイミングとメモリ管理

#### メモリベースの記録方式
パフォーマンスとDynamoDBへの接続コストを考慮し、以下の方式を採用する：

1. **セッション開始時**: CallSessionオブジェクトをメモリ上で初期化
2. **会話中**: 各発話をConversationHistoryのリストとしてメモリに保持
3. **セッション終了時（切電時）**: 
   - 初めてDynamoDBに接続
   - CallSessionと全ConversationHistoryを一括で保存
   - 最終ステータスと通話時間を含めた完全な情報を記録

#### メリット
- 通話中のDynamoDBアクセスを排除し、レイテンシーを最小化
- DynamoDBへの書き込み回数を削減し、コストを最適化
- 通話中の一時的なエラーが記録処理に影響しない

### 5. SessionManagerとの統合

既存のSessionManagerクラスを拡張し、メモリベースの記録を実装する。

```python
class SessionManager:
    def __init__(self, session_repository: CallSessionRepository):
        self.session_repository = session_repository
        self._current_session: Optional[CallSession] = None
        self._conversation_histories: List[ConversationHistory] = []
        # 既存のコード...
    
    async def on_session_start(self):
        # セッション開始時：メモリ上でCallSessionを初期化
        self._current_session = CallSession(...)
        self._conversation_histories = []
        
    async def on_conversation_update(self, speaker: str, transcript: str):
        # 会話中：メモリ上のリストに追加
        history = ConversationHistory(...)
        self._conversation_histories.append(history)
    
    async def terminate_session(self, reason: TerminationReason) -> None:
        """セッションを終了する（終了理由必須）"""
        if self._current_agent_session:
            # 終了理由をuserdataに設定
            await self._current_agent_session.userdata.set_termination_reason(reason.value)
            # セッションをクローズ
            await self._current_agent_session.aclose()
    
    @session.on("close")
    def on_close(ev: CloseEvent):
        """セッション終了イベントハンドラー"""
        async def handle_close():
            # userdataから終了理由を判断
            reason = self._determine_reason_from_userdata()
            # DB用の状態にマッピング
            conversation_state = self._map_to_conversation_state(reason)
            # DynamoDBに保存
            await self.on_session_end(conversation_state.value)
            
        asyncio.create_task(handle_close())
        
    async def on_session_end(self, final_status: str):
        # セッション終了時：DynamoDBに一括保存
        if self._current_session:
            self._current_session.conversation_state = final_status
            self._current_session.phone_time_seconds = self._calculate_duration()
            
            # DynamoDBへの保存（初めての接続）
            await self.session_repository.save_session(self._current_session)
            for history in self._conversation_histories:
                await self.session_repository.save_conversation_history(history)
```

### 6. 終了理由の管理

セッション終了理由は`userdata`で管理し、LiveKitの`session.on("close")`イベントで処理する。

```python
# SessionUserDataに終了理由フィールドを追加
class SessionUserData(BaseModel):
    termination_reason: str | None = Field(default=None, description="終了理由")
    
    async def set_termination_reason(self, reason: str) -> None:
        """終了理由を安全に設定"""
        async with self._lock:
            super().__setattr__("termination_reason", reason)
```

## 理由

1. **メモリベース記録の採用**
   - 通話中のレイテンシーを最小化し、ユーザー体験を向上
   - DynamoDBへの接続は切電時の1回のみで、接続エラーのリスクを低減
   - 書き込み回数を削減し、DynamoDBの利用コストを最適化

2. **SessionTerminatorの廃止**
   - LiveKitの`session.aclose()`を直接使用することで、より自然な実装に
   - 終了理由を`userdata`で管理することで、非同期処理の複雑さを回避
   - `session.on("close")`イベントで一元的に終了処理を管理

3. **リポジトリパターンの採用**
   - データアクセスロジックをビジネスロジックから分離
   - テスト時にモックではなく実際のDynamoDB Localを使用可能
   - 将来的に他のデータストアへの切り替えが容易

4. **DynamoDBの使用**
   - Issueで指定された要件
   - スケーラビリティが高く、サーバーレスアプリケーションに適している
   - AWS環境との親和性が高い

5. **2つのテーブル構成**
   - セッション情報と会話履歴を分離することで、クエリの最適化が可能
   - 会話履歴は時系列順にソートして取得可能

6. **既存コードとの統合**
   - SessionManagerを拡張することで、既存の処理フローを大きく変更せずに実装可能
   - LiveKitとの連携も維持される

## 結果

この設計により、以下が実現される：

1. 通話セッションの完全な記録と後からの参照が可能
2. テスト環境でDynamoDB Localを使用した統合テストが実施可能
3. 将来的な拡張（録音データの追加等）にも対応しやすい構造
4. 既存システムへの影響を最小限に抑えた実装

## 備考

- 録音データの保存は今回のスコープ外だが、将来的にCallSessionモデルにrecording_urlフィールドを追加することで対応可能
- 切電時の保存処理でエラーが発生した場合でも、通話終了処理は継続する（ベストエフォート）
- メモリ使用量は通話時間に比例するが、テキストデータのみなので実用上問題にならない
- 異常終了時のデータロストを防ぐため、将来的にはセッション情報の定期的なチェックポイント機能の追加を検討