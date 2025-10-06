# ADR-001: マルチエージェント対応アーキテクチャへのリファクタリング

## ステータス
承認済み

## コンテキスト
現在のシステムは電話注文受付AIエージェントのみを実装している。

LiveKit Agentsフレームワークのworkflow機能を活用することで、将来的にマルチエージェントシステムへの拡張が可能な設計とする。以下は拡張可能性の例：
- ユーザーからの問い合わせ対応エージェント（構想例）
- 店舗の席予約受付エージェント（構想例）

**注意**: これらの追加エージェントは現時点では実装予定はなく、アーキテクチャの拡張性を示すための例である。

### 現在の問題点
1. **コードの肥大化**
   - `data_classes.py`が971行で複数の責務が混在
   - `SessionManager`が823行でGod Objectアンチパターン
   - `LiveKitAgent`にビジネスロジックとLiveKit統合が混在

2. **責務の不明確さ**
   - `phone_agent.py`は実質的にプロンプト定義のみ
   - ビジネスロジックが複数のレイヤーに散在
   - テストが困難な構造

3. **拡張性の欠如**
   - 新しいエージェント追加時の影響範囲が大きい
   - 共通機能の再利用が困難

## 決定事項

### 1. ディレクトリ構造の再編成

```
camel-ai-call-backend-python/
├── app/                            # アプリケーション本体
│   ├── core/                       # 共通基盤
│   │   ├── models/                 # 共通データモデル
│   │   │   ├── store.py           # StoreInfo, Menu, MenuItem等
│   │   │   ├── session.py         # SessionUserData等
│   │   │   └── common.py          # 共通のEnum、エラー等
│   │   │
│   │   ├── services/               # 共通ビジネスロジック
│   │   │   ├── store_service.py   # 店舗情報管理
│   │   │   ├── menu_service.py    # メニュー管理
│   │   │   ├── pricing_service.py # 価格計算
│   │   │   └── business_hours.py  # 営業時間計算
│   │   │
│   │   ├── infrastructure/         # インフラ層
│   │   │   ├── db/                 # データアクセス
│   │   │   │   ├── dynamo_client.py
│   │   │   │   └── repositories/
│   │   │   └── livekit/           # LiveKit共通
│   │   │       └── provider_factory.py # STT/TTS/LLM作成
│   │   │
│   │   ├── config/                 # 設定管理
│   │   │   ├── __init__.py        # 設定取得関数
│   │   │   └── settings.py        # 環境変数の一括定義
│   │   │
│   │   ├── errors/                 # エラー処理
│   │   │   ├── error_types.py     # エラー分類
│   │   │   ├── error_handler.py   # 統一ハンドラー
│   │   │   └── messages.yaml      # エラーメッセージ
│   │   │
│   │   └── logging/                # ログ管理
│   │       └── setup.py           # ログ設定とSessionLoggerAdapter
│   │
│   ├── agents/                     # エージェント定義
│   │   ├── base_agent.py          # 基底エージェントクラス
│   │   ├── router_agent.py        # 初期振り分けエージェント（将来拡張用）
│   │   └── phone_order_agent.py   # 電話注文エージェント
│   │   # 以下は拡張例（実装予定なし）
│   │   # ├── inquiry_agent.py     # 問い合わせエージェント（構想例）
│   │   # └── reservation_agent.py # 予約エージェント（構想例）
│   │
│   ├── tools/                      # function_tools
│   │   ├── common/                 # 共通ツール
│   │   │   ├── agent_transfer.py  # エージェント切り替え
│   │   │   ├── session_tools.py   # セッション管理
│   │   │   └── transfer_tools.py  # 電話転送機能
│   │   │
│   │   └── phone_order/           # 注文用ツール
│   │       ├── pickup_time_tools.py
│   │       └── order_tools.py
│   │   # 以下は拡張例（実装予定なし）
│   │   # └── reservation/         # 予約用ツール（構想例）
│   │
│   ├── prompts/                    # プロンプト管理
│   │   ├── __init__.py
│   │   ├── prompt_builder.py      # 統一プロンプトビルダー
│   │   ├── dynamic_prompt_manager.py  # 動的プロンプト更新
│   │   ├── templates/             # YAMLテンプレート
│   │   │   ├── base_agent.yaml
│   │   │   └── phone_order.yaml
│   │   │   # 以下は拡張例（実装予定なし）
│   │   │   # ├── inquiry.yaml    # 問い合わせ用（構想例）
│   │   │   # └── reservation.yaml # 予約用（構想例）
│   │   └── sections/              # モジュール化されたセクション
│   │       ├── retry_management.py
│   │       ├── pickup_time_rules.py
│   │       ├── conversation_flow.py
│   │       └── transfer_guidance.py
│   │
│   ├── livekit_operations/         # LiveKit操作の抽象化
│   │   ├── __init__.py
│   │   ├── speech_operations.py   # 発話操作
│   │   └── transfer_operations.py # 転送操作
│   │
│   └── session/                    # セッション管理
│       ├── userdata.py            # エージェント間共有データ
│       ├── session_manager.py     # セッション初期化
│       ├── event_coordinator.py   # イベント処理
│       ├── timer_manager.py       # タイマー管理
│       ├── session_recorder.py    # データ記録
│       └── termination_coordinator.py # 切電処理の統一管理
│
└── main.py                        # エントリーポイント
```

### 2. SessionManagerの責務分離

現在のSessionManager（823行）を以下に分割：

#### 分離方針
- プロバイダ作成（STT/TTS/LLM）は各エージェントの責務とする
- LiveKit Agentsフレームワークの抽象化を活用し、不要な共通化を避ける

#### 分割後のコンポーネント

- **SessionLifecycleManager**: セッションライフサイクル管理（～100行）
  - セッションの開始・終了
  - 各コンポーネントの調整
  
- **EventCoordinator**: イベントハンドリング調整（～150行）
  - user_input_transcribed
  - agent_state_changed
  - conversation_item_added
  
- **TimerManager**: 各種タイマー管理（～200行）
  - GlobalTimeoutTimer: 20分のグローバルタイムアウト
  - CloseTimer: 会話終了後5秒の自動切断
  - InactivityTimer: 無活動検出とリマインダー
  
- **InactivityManager**: 無活動検出とリマインダー管理（～150行）
  - 10秒の無活動検出
  - 最大2回のリマインダー送信
  - 3回目で自動終了
  
- **ConversationRecorder**: 会話記録管理（～100行）
  - 会話履歴のバッファリング
  - セッション終了時の一括保存
  
- **ParticipantManager**: 参加者接続管理（～100行）
  - SIP参加者の接続処理
  - 電話番号の抽出と記録

#### 調整役クラス
- **SessionOrchestrator**: 各コンポーネントの調整（～50行）
  - 上記コンポーネントの統合管理
  - セッション作成から終了までのワークフロー

### 3. データモデルの再構成

`data_classes.py`（971行）を機能別に分割：

- `core/models/store.py`: 店舗関連モデル
- `core/models/menu.py`: メニュー関連モデル
- `core/models/order.py`: 注文関連モデル
- `core/models/session.py`: セッション関連モデル

### 4. エージェント設計パターン

LiveKit Workflowを活用した設計：

```python
# 基底エージェント
class BaseRestaurantAgent(Agent):
    def __init__(self, session):
        super().__init__(session)
        self.store_info = session.userdata.store_info
        # 各エージェントが自身のプロバイダを作成
        self.stt = self._create_stt()
        self.tts = self._create_tts()
        self.llm = self._create_llm()
    
    @abstractmethod
    def _create_stt(self) -> deepgram.STT:
        """エージェント固有のSTT設定"""
        pass
    
    @abstractmethod
    def _create_tts(self) -> google.TTS:
        """エージェント固有のTTS設定"""
        pass
    
    @abstractmethod
    def _create_llm(self) -> openai.LLM:
        """エージェント固有のLLM設定"""
        pass
        
# 将来の拡張例：ルーターエージェント（現在は実装予定なし）
# class RouterAgent(BaseRestaurantAgent):
#     def _create_tts(self) -> google.TTS:
#         return google.TTS(voice_name="ja-JP-Wavenet-D")
#     
#     @function_tool()
#     async def route_to_order_agent(self):
#         return PhoneOrderAgent(self.session)

# 注文エージェント
class PhoneOrderAgent(BaseRestaurantAgent):
    def _create_stt(self) -> deepgram.STT:
        # 電話音質に最適化
        return deepgram.STT(
            model="nova-2-general",
            language="ja-JP",
            interim_results=True,
            smart_format=True
        )
    
    def _create_tts(self) -> google.TTS:
        # ビジネス向けのフォーマルな声
        return google.TTS(
            voice_name="ja-JP-Standard-B",
            speaking_rate=1.0
        )
```

### 5. ビジネスロジックとLiveKit機能の分離

function_tool内での発話はLiveKit Agentsの正当な使い方だが、テスト容易性のために以下の分離を行う：

#### ビジネスロジック層（LiveKit非依存）
```python
# business/transfer_service.py
class TransferService:
    """転送に関するビジネスロジック"""
    
    def can_transfer_now(self) -> tuple[bool, str]:
        """現在転送可能かどうかを判定"""
        # 営業時間チェックなどの純粋なビジネスロジック
        return True, ""

# business/retry_service.py
class RetryService:
    """リトライ管理のビジネスロジック"""
    
    def should_terminate(self, retry_count: int) -> bool:
        """リトライ上限に達したかを判定"""
        return retry_count >= self.max_retries
```

#### LiveKit操作層（モック可能）
```python
# agent/livekit_operations.py
class LiveKitOperations:
    """LiveKit固有の操作を抽象化"""
    
    async def say_and_wait(self, message: str, allow_interruptions: bool = False):
        """発話して完了を待つ"""
        if hasattr(self.agent, 'session') and self.agent.session:
            speech_handle = self.agent.session.say(message, allow_interruptions)
            await speech_handle
    
    def transfer_sip_participant(self, participant_identity: str, phone_number: str):
        """SIP参加者を転送"""
        # LiveKit APIを使った転送処理
```

#### function_tool実装
```python
@function_tool()
async def transfer_to_store(self) -> str:
    # ビジネスロジック（テスト可能）
    can_transfer, reason = self.transfer_service.can_transfer_now()
    if not can_transfer:
        return f"FAILED: {reason}"
    
    # LiveKit操作（モック可能）
    await self.livekit_ops.say_and_wait("転送いたします")
    
    # 転送実行
    result = self.livekit_ops.transfer_sip_participant(...)
    return "SUCCESS"
```

この分離により：
- ビジネスロジックは単体テスト可能
- LiveKit操作はモックで置き換え可能
- function_tool内でのLiveKit機能使用は維持

### 6. プロンプト管理の統一化

現状、プロンプトの組み立てが複数箇所に散在している問題を解決：

#### プロンプトテンプレート化
```yaml
# prompts/templates/base_agent_prompt.yaml
base_agent:
  greeting: |
    あなたは{store_name}の電話注文受付スタッフです。
    丁寧で自然な日本語で対応し、お客様の注文を正確に聞き取り、確認しながら注文を完了させます。

# prompts/templates/phone_order_prompt.yaml
phone_order:
  conversation_flow:
    - step: order_confirmation
      prompt: |
        テイクアウト注文の確認 - ユーザーの「はい」「いいえ」などの応答を直接判断
```

#### 統一されたプロンプトビルダー
```python
# prompts/prompt_builder.py
class PromptBuilder:
    """エージェント用プロンプトの統一的な構築"""
    
    def build_agent_prompt(
        self, 
        agent_type: str,
        store_info: StoreInfo,
        features: list[str],
        context_data: dict
    ) -> str:
        """エージェントタイプに応じたプロンプトを構築"""
        # テンプレートのロードと組み立て
```

#### プロンプトセクションのモジュール化
```python
# prompts/sections/
├── retry_management.py     # リトライ管理セクション
├── pickup_time_rules.py    # 受取時間ルールセクション
├── conversation_flow.py    # 会話フローセクション
└── transfer_guidance.py    # 転送ガイダンスセクション
```

#### 動的プロンプト管理
```python
# prompts/dynamic_prompt_manager.py
class DynamicPromptManager:
    """実行時のプロンプト動的更新"""
    
    def update_available_functions(self, base_prompt: str, functions: list[str]) -> str:
        """利用可能な関数に応じてプロンプトを更新"""
```

この設計により：
- プロンプトの各部分が独立して管理可能
- 共通セクションを複数エージェントで共有
- YAMLテンプレートで構造が明確化
- 新しいエージェントへの拡張が容易

### 7. 共有サービス層

エージェント間で共有されるビジネスロジック：

- **StoreService**: 店舗情報・営業時間管理
- **MenuService**: メニュー・商品管理
- **PricingService**: 価格計算ロジック
- **TransferService**: 転送可否判定ロジック
- **RetryService**: リトライ管理ロジック

## リファクタリングルール

### 1. 不要な存在確認の削除
- `__init__`で初期化される変数の存在確認は不要
- ライブラリが提供することが保証されている属性の確認は不要

```python
# ❌ 不要な例
if hasattr(self.agent, 'session') and self.agent.session:
    self.agent.session.say("メッセージ")

# ✅ 良い例
self.agent.session.say("メッセージ")
```

### 2. 自明なコメントの削除
- コードから明らかな内容のコメントは削除
- ビジネスロジックの理由や複雑な処理の説明は残す

```python
# ❌ 不要なコメント
# セッションを開始
await session.start()

# ✅ 必要なコメント
# 営業時間外の転送を防ぐため、現在時刻をチェック
if not self.is_within_business_hours():
    return "FAILED: 営業時間外"
```

### 3. 防御的プログラミングの適切な使用
- 外部入力や非同期処理の結果は適切にチェック
- 内部状態や初期化済みオブジェクトの過剰なチェックは避ける

## 電話転送機能の実装方針

### 背景
電話転送機能は複数のエージェントで必要となる共通機能である。実装方法として以下の2つのアプローチが考えられる：
1. 共通function_toolとして実装
2. 単独のTransferAgentとして実装

### 決定：共通function_toolアプローチ

電話転送は「機能」であって「役割」ではないため、共通ツールとして実装する。

```python
# app/tools/common/transfer_tools.py
class TransferTools:
    """全エージェント共通の転送ツール"""
    
    def __init__(self, transfer_service: TransferService, livekit_ops: LiveKitOperations):
        self.transfer_service = transfer_service
        self.livekit_ops = livekit_ops
    
    @function_tool(description="店舗への電話転送を実行する")
    async def transfer_to_store(self, context: RunContext) -> str:
        # ビジネスロジック（転送可否判定）
        can_transfer, reason = self.transfer_service.can_transfer_now()
        if not can_transfer:
            return f"FAILED: {reason}"
        
        # LiveKit操作（転送実行）
        await self.livekit_ops.say_and_wait("それではお繋ぎいたします")
        result = await self.livekit_ops.transfer_sip_participant(
            context.userdata.participant_identity,
            store_phone_number
        )
        
        return "SUCCESS" if result else "FAILED: 転送エラー"
```

### 各エージェントでの使用
```python
class PhoneOrderAgent(BaseRestaurantAgent):
    def __init__(self):
        super().__init__()
        self.transfer_tools = TransferTools(
            transfer_service=TransferService(),
            livekit_ops=LiveKitOperations(self)
        )

# 将来の拡張例
class InquiryAgent(BaseRestaurantAgent):
    def __init__(self):
        super().__init__()
        self.transfer_tools = TransferTools(...)  # 同じツールを使用
```

### この設計の利点
- **シンプル**: 各エージェントが直接転送機能を呼び出せる
- **一貫性**: ユーザーは同じエージェントと会話を継続
- **保守性**: 転送ロジックが一箇所に集約
- **拡張性**: 新しいエージェントも同じツールを利用可能

## 切電処理の統一化（オブザーバーパターン）

現在の問題：
- 各場所で`session.aclose()`を呼んでいる
- 終了理由を事前に`userdata`に設定する必要があるが、忘れやすい
- エージェント固有の終了処理が散在

### 解決策：TerminationCoordinator

```python
# session/termination_coordinator.py
class TerminationCoordinator:
    """切電処理の統一管理（オブザーバーパターン）"""
    
    def __init__(self):
        self.handlers: list[TerminationHandler] = []
    
    def register_handler(self, handler: TerminationHandler):
        """終了ハンドラーを登録"""
        self.handlers.append(handler)
    
    async def terminate(self, reason: TerminationReason, context: dict):
        """切電処理を実行"""
        # 1. すべてのハンドラーに通知
        for handler in self.handlers:
            try:
                await handler.on_termination(reason, context)
            except Exception as e:
                logger.error(f"Termination handler error: {e}")
        
        # 2. 最後にセッションを閉じる
        if session := context.get("session"):
            await session.aclose()
```

### ハンドラーの実装例

```python
# 共通ハンドラー：会話履歴の保存
class SessionRecordingHandler(TerminationHandler):
    async def on_termination(self, reason: TerminationReason, context: dict):
        # 終了理由を自動的に記録（忘れ防止）
        await context["userdata"].set_termination_reason(reason.value)
        await self.save_conversation_history()

# エージェント固有ハンドラー：注文保存
class OrderAgentHandler(TerminationHandler):
    async def on_termination(self, reason: TerminationReason, context: dict):
        if reason == TerminationReason.ORDER_COMPLETED:
            await self.save_order_to_database()
```

### function_tool内での使用

```python
@function_tool()
async def end_call(self, context: RunContext) -> dict:
    # 終了処理を一元的に実行
    await self.termination_coordinator.terminate(
        TerminationReason.CONVERSATION_COMPLETED,
        {"session": self.session, "userdata": context.userdata}
    )
    return {"success": True}
```

この設計により：
- 終了理由の設定忘れを防止
- 切電処理の一元管理
- エージェント固有処理の明確な分離
- エラー耐性（一つのハンドラーが失敗しても他は実行）

## エラーハンドリングの統一方針

### エラーの分類と処理

```python
# app/core/errors/error_types.py
class ErrorType(Enum):
    RECOVERABLE = "recoverable"      # リトライ可能なエラー
    USER_ERROR = "user_error"        # ユーザー起因のエラー
    SYSTEM_ERROR = "system_error"    # システムエラー
    CRITICAL = "critical"            # 致命的エラー

# app/core/errors/error_handler.py
class UnifiedErrorHandler:
    """統一エラーハンドリング"""
    
    @staticmethod
    def handle(error: Exception, context: dict) -> ErrorResponse:
        error_type = classify_error(error)
        
        # ユーザー向けメッセージ
        user_message = get_user_friendly_message(error_type)
        
        # ログ出力（構造化ログ）
        logger.error(
            "Error occurred",
            extra={
                "error_type": error_type.value,
                "error_class": error.__class__.__name__,
                "context": context,
                "traceback": traceback.format_exc()
            }
        )
        
        return ErrorResponse(
            user_message=user_message,
            should_retry=error_type == ErrorType.RECOVERABLE,
            should_terminate=error_type == ErrorType.CRITICAL
        )
```

### エラーメッセージの管理

```yaml
# app/core/errors/messages.yaml
error_messages:
  system_error:
    default: "申し訳ございません。システムエラーが発生しました。"
  network_error:
    default: "通信エラーが発生しました。もう一度お試しください。"
  validation_error:
    item_not_found: "申し訳ございません。該当する商品が見つかりません。"
```

## 設定管理の統一

### 環境変数の一括管理

現在の問題：
- 環境変数の取得が各所に散在（`os.getenv()`の多用）
- 必須環境変数の存在チェックが不統一
- 環境変数の型変換やデフォルト値が各所でバラバラ

### 解決策：プロセス起動時の一括読み込み

```python
# app/core/config/settings.py
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """アプリケーション全体の設定
    
    プロセス起動時に環境変数から一括で読み込み、
    型検証とバリデーションを行う
    """
    
    # アプリケーション基本設定
    app_name: str = "restaurant-phone-agent"
    app_env: str = "development"
    log_level: str = "INFO"
    
    # LiveKit設定
    livekit_url: str
    livekit_api_key: str
    livekit_api_secret: str
    
    # AWS設定
    aws_region: str = "ap-northeast-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    dynamodb_table_name: str
    
    # 店舗設定
    store_phone_number: str
    store_delivery_id: str
    
    # OpenAI設定
    openai_api_key: str
    openai_model: str = "gpt-4"
    
    # Google TTS設定
    google_tts_voice_name: str = "ja-JP-Standard-B"
    google_application_credentials: Optional[str] = None
    
    # Deepgram設定
    deepgram_api_key: str
    deepgram_model: str = "nova-2-general"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        
        # 環境変数が見つからない場合のエラーメッセージをカスタマイズ
        @classmethod
        def parse_env_var(cls, field_name: str, raw_val: str) -> str:
            if field_name in cls.schema()["required"] and not raw_val:
                raise ValueError(f"必須環境変数 {field_name.upper()} が設定されていません")
            return raw_val
```

### 設定の初期化と依存性注入

```python
# app/core/config/__init__.py
from functools import lru_cache
from .settings import Settings

@lru_cache()
def get_settings() -> Settings:
    """設定のシングルトンインスタンスを取得
    
    アプリケーション起動時に一度だけ環境変数を読み込み、
    以降はキャッシュされたインスタンスを返す
    """
    return Settings()

# main.py でのプロセス起動時の検証
from app.core.config import get_settings

def validate_environment():
    """起動時の環境変数検証"""
    try:
        settings = get_settings()
        logger.info(f"環境変数の読み込み完了: {settings.app_env}")
        return settings
    except ValidationError as e:
        logger.error("必須環境変数が不足しています:")
        for error in e.errors():
            logger.error(f"  - {error['loc'][0]}: {error['msg']}")
        sys.exit(1)

# アプリケーション起動時
if __name__ == "__main__":
    settings = validate_environment()
    # 以降、settings を各コンポーネントに注入
```

### 各コンポーネントでの使用例

```python
# app/agents/phone_order_agent.py
class PhoneOrderAgent:
    def __init__(self, settings: Settings):
        self.settings = settings
        # 環境変数は settings 経由でアクセス
        self.llm = openai.LLM(
            api_key=settings.openai_api_key,
            model=settings.openai_model
        )

# app/core/infrastructure/livekit/provider_factory.py
class ProviderFactory:
    def __init__(self, settings: Settings):
        self.settings = settings
    
    def create_stt(self) -> deepgram.STT:
        return deepgram.STT(
            api_key=self.settings.deepgram_api_key,
            model=self.settings.deepgram_model
        )
```

この設計により：
- 環境変数の取得が一箇所に集約
- 必須環境変数の存在が起動時に保証される
- 型安全性が確保される
- 環境差分は `.env` ファイルの差分のみで管理
- 新しい環境の追加時もコード変更不要

## ロギングの統一

### 現状の課題
- ログ形式が各モジュールで不統一
- セッション単位でのログ追跡が困難
- エラー発生時のコンテキスト情報が不足

### 解決策：統一ログ形式とセッションID付与

```python
# app/core/logging/setup.py
import logging
import sys
from typing import Optional

def setup_logging(settings: Settings) -> None:
    """アプリケーション全体のログ設定"""
    
    # ログフォーマットの統一
    log_format = "%(asctime)s - %(name)s - %(levelname)s - [%(session_id)s] - %(message)s"
    
    # 本番環境ではJSON形式
    if settings.app_env == "production":
        log_format = '{"time":"%(asctime)s","name":"%(name)s","level":"%(levelname)s","session_id":"%(session_id)s","message":"%(message)s"}'
    
    logging.basicConfig(
        level=getattr(logging, settings.log_level),
        format=log_format,
        stream=sys.stdout
    )

class SessionLoggerAdapter(logging.LoggerAdapter):
    """セッションIDを自動的に付与するアダプター"""
    
    def __init__(self, logger: logging.Logger, session_id: Optional[str] = None):
        super().__init__(logger, {"session_id": session_id or "no-session"})
    
    def process(self, msg, kwargs):
        # session_idを常にログに含める
        return msg, {**kwargs, "extra": {**self.extra, **kwargs.get("extra", {})}}
```

### 使用方法

```python
# app/agents/phone_order_agent.py
import logging
from app.core.logging.setup import SessionLoggerAdapter

class PhoneOrderAgent:
    def __init__(self, session_id: str, settings: Settings):
        # セッションID付きのロガーを作成
        base_logger = logging.getLogger(__name__)
        self.logger = SessionLoggerAdapter(base_logger, session_id)
        self.settings = settings
    
    async def interpret_pickup_time(self, user_utterance: str):
        self.logger.info(f"受取時間の解釈を開始: {user_utterance}")
        
        try:
            result = await self._process_pickup_time(user_utterance)
            self.logger.info(f"受取時間の解釈成功: {result}")
            return result
            
        except Exception as e:
            self.logger.error(f"受取時間の解釈エラー: {e}", exc_info=True)
            raise
```

### 出力例

```
# 開発環境
2024-01-20 10:15:23 - phone_order_agent - INFO - [session-abc123] - 受取時間の解釈を開始: 明日の12時
2024-01-20 10:15:24 - phone_order_agent - INFO - [session-abc123] - 受取時間の解釈成功: 2024-01-21 12:00

# 本番環境（JSON形式）
{"time":"2024-01-20 10:15:23","name":"phone_order_agent","level":"INFO","session_id":"session-abc123","message":"受取時間の解釈を開始: 明日の12時"}
```

この設計により：
- **ログ形式の統一** - 全モジュールで同じフォーマット
- **セッションIDの自動付与** - SessionLoggerAdapterを使用するだけ
- **シンプルな実装** - 標準ライブラリのみで実現
- **既存コードへの影響最小** - logger作成部分を変更するだけ

## テスト戦略

### テストピラミッドの考え方

```
         /\
        /  \  E2E Tests (5%)
       /    \ - 実際のLiveKit環境での動作確認
      /------\
     /        \ Integration Tests (25%)
    /          \ - DB接続、外部API呼び出し
   /------------\
  /              \ Unit Tests (70%)
 /                \ - ビジネスロジック、バリデーション
/------------------\
```

### 重点的にテストすべき領域

#### 必須：ビジネスロジック（単体テスト）

```python
# tests/unit/business/test_pickup_time_validator.py
class TestPickupTimeValidator:
    def test_営業時間内の判定(self):
        # 純粋な計算ロジックのテスト
        validator = PickupTimeValidator(...)
        result = validator.is_within_business_hours(
            datetime(2024, 1, 20, 12, 0),
            business_hours
        )
        assert result is True
    
    def test_最短受取時間の計算(self):
        # 調理時間を考慮した計算のテスト
        result = validator.calculate_earliest_pickup(
            current_time=datetime(2024, 1, 20, 11, 30),
            cooking_time=15
        )
        assert result == datetime(2024, 1, 20, 12, 0)
```

#### 必須：データ処理（単体テスト）

```python
# tests/unit/services/test_order_service.py
class TestOrderService:
    def test_注文金額計算_税込み価格(self):
        # 税計算のロジックテスト
        service = OrderService()
        result = service.calculate_total_with_tax(
            price=1000, tax_rate=10
        )
        assert result == 1100
    
    def test_商品バリデーション(self):
        # 商品の存在確認、在庫チェック
        result = service.validate_order_items([
            {"item_id": "123", "quantity": 2}
        ])
        assert result.valid is True
```

#### 必須：DB操作（統合テスト）

```python
# tests/integration/db/test_repositories.py
class TestOrderRepository:
    @pytest.fixture
    def test_db(self):
        # テスト用DBまたはDynamoDB Local
        return create_test_database()
    
    async def test_注文の保存と取得(self, test_db):
        repo = OrderRepository(test_db)
        order = Order(...)
        
        # 保存
        await repo.save(order)
        
        # 取得して検証
        saved_order = await repo.get(order.id)
        assert saved_order.total_amount == order.total_amount
```

### LiveKit関連のテスト方針

#### 最小限のモック（単体テスト）

```python
# tests/unit/agents/test_phone_order_agent.py
class TestPhoneOrderAgent:
    def test_function_tool_interpret_pickup_time(self):
        # LiveKit自体はモックせず、ビジネスロジックのみテスト
        agent = PhoneOrderAgent(settings=mock_settings)
        
        result = await agent.interpret_pickup_time({
            "user_utterance": "明日の12時",
            "date": "2024-01-21",
            "time": "12:00",
            "needs_clarification": False,
            "interpretation_type": "absolute"
        }, mock_context)
        
        assert result["valid"] is True
        assert result["display_time"] == "12:00"
```

#### LiveKit操作の境界でモック

```python
# tests/unit/livekit_operations/test_speech_operations.py
class TestSpeechOperations:
    def test_say_and_wait(self):
        # LiveKitのsessionだけをモック
        mock_session = Mock()
        mock_session.say = AsyncMock()
        
        ops = LiveKitOperations(mock_session)
        await ops.say_and_wait("テストメッセージ")
        
        mock_session.say.assert_called_once_with(
            "テストメッセージ", 
            allow_interruptions=False
        )
```

### テスト対象外とする領域

#### LiveKitフレームワーク内部の動作
- WebRTC接続
- 音声認識/合成の精度
- リアルタイム通信

#### 外部サービスの振る舞い
- OpenAI APIの応答内容
- Deepgramの音声認識結果
- Google TTSの音声品質

### 実用的なテストヘルパー

```python
# tests/helpers/builders.py
class TestDataBuilder:
    """テストデータの作成を簡単にするビルダー"""
    
    @staticmethod
    def store_info(**kwargs):
        defaults = {
            "name": "テスト店舗",
            "phone_number": "03-1234-5678",
            "business_hours": [...],
        }
        return StoreInfo(**{**defaults, **kwargs})
    
    @staticmethod
    def menu_item(**kwargs):
        defaults = {
            "id": "test-item-1",
            "name": "テスト商品",
            "price": 1000,
            "available": True,
        }
        return MenuItem(**{**defaults, **kwargs})
```

### 推奨するテスト配分

```
ビジネスロジック: 90%以上のカバレッジ
- 価格計算、バリデーション、日時処理

DB操作: 主要なCRUD操作をカバー
- 保存、取得、更新の基本フロー

LiveKit統合: 境界部分のみ
- function_toolの入出力
- エラーハンドリング

E2E: 最重要シナリオのみ
- 注文完了までの基本フロー
```

この方針により：
- **高いROI** - ビジネスロジックに集中してテスト効果を最大化
- **保守性** - 複雑なモックを避けてテストの理解しやすさを維持
- **実用性** - 本当に壊れやすい部分に注力
- **開発速度** - LiveKitの仕様変更に振り回されない

## 結果として期待される効果

1. **拡張性の向上**
   - 新しいエージェントの追加が容易
   - 既存コードへの影響を最小化
   - エージェントごとに最適化されたプロバイダ設定

2. **保守性の改善**
   - 責務が明確で理解しやすい構造
   - 各コンポーネントが独立してテスト可能
   - SessionManagerが823行から複数の100-200行のクラスに分割

3. **再利用性の向上**
   - 共通ロジックの重複を排除
   - エージェント間でのコード共有
   - LiveKitフレームワークの抽象化を活用

4. **LiveKit Workflowの活用**
   - フレームワークの機能を最大限活用
   - 動的なエージェント切り替えが可能
   - 不要な抽象化レイヤーを避ける

## 移行計画

### 移行方針

**重要**: 既存コードは一切修正せず、新規ファイルの作成によってリファクタリングを進める。

- 既存システムと新システムを並行稼働させながら段階的に移行
- 各フェーズで動作確認可能な状態を維持
- `app/`ディレクトリに新システムを構築
- 最終的に既存コードを削除して移行完了

### Phase 1: マルチエージェント基盤（1-2日）
**目標**: 最小限の新SessionManagerでエージェントハンドオフを実証

```
1. app/ディレクトリ構造の作成
2. 新しいシンプルなSessionManager（最小限）
3. 基底エージェントクラス
4. 初期振り分けエージェント
5. 電話注文エージェント（挨拶のみ）
6. 新しいmain_new.py（既存と並行稼働）
```

**成果物**: 新システムでハンドオフが動作

### Phase 2: 設定管理とロギング基盤（1日）
**目標**: 新システム用の設定管理とログ

```
1. app/core/config/settings.py
2. SessionLoggerAdapter
3. 新システム用の.env設定追加
```

**成果物**: 環境変数の一括管理とセッションIDログ

### Phase 3: 会話フローの調整（1日）
**目標**: 既存システムと同じ会話フローの実現

```
1. RouterAgentが最初の挨拶を実行
   - 既存のon_enterの挨拶文をRouterAgentに移植
   - 「テイクアウト注文でよろしいでしょうか？」の確認
2. テイクアウト注文の場合のハンドオフ
   - PhoneOrderAgentへの遷移
   - 受取時間のヒアリングから開始
3. プロンプトの調整
   - RouterAgent: 初期挨拶と振り分けのみ
   - PhoneOrderAgent: 受取時間から会話を開始
```

**成果物**: 既存と同じ会話フローが実現される

### Phase 4: 受取時間処理の完全実装（2日）
**目標**: 既存と同等の受取時間処理

```
1. PickupTimeValidator（既存の全機能）
   - 営業時間チェック
   - 臨時営業時間対応
   - 最短受取時間計算
2. interpret_pickup_time function_tool
3. save_order_datetime function_tool
```

**成果物**: 受取時間の解釈が既存と同等に動作

### Phase 5: 商品注文処理の完全実装（2日）
**目標**: 既存と同等の商品注文処理

```
1. OrderService（既存の全機能）
   - 商品バリデーション
   - オプション処理
   - 価格計算（税込み）
2. OrderValidator（新規分離）
3. parse_order_items function_tool
4. save_order_items function_tool
```

**成果物**: 商品注文が既存と同等に動作

### Phase 6: 会話制御機能の実装（2日）
**目標**: リトライ、タイマー、終了処理

```
1. リトライ管理機能
2. check_and_increment_retry function_tool
3. タイマー機能（20分、無活動、終了後5秒）
4. end_call function_tool
5. TerminationCoordinator
```

**成果物**: 会話制御が既存と同等に動作

### Phase 7: 転送機能とDB永続化（2日）
**目標**: 転送と会話履歴保存

```
1. transfer_to_store function_tool
2. ConversationRepository
3. 会話履歴の保存処理
4. SessionRecorder
```

**成果物**: 転送と履歴保存が動作

### Phase 8: プロンプト管理と最終調整（1日）
**目標**: YAMLプロンプトと細かい調整

```
1. YAMLプロンプト管理システム
2. 既存プロンプトの移行
3. エラーハンドリング統一
4. 動作の微調整
```

**成果物**: 既存と完全に同等の動作

### Phase 9: 切り替えとクリーンアップ（1日）
**目標**: 新システムへの完全移行

```
1. 新旧システムの比較テスト
2. main.pyを新システムに切り替え
3. 既存コードの削除
4. ドキュメント更新
```

**成果物**: 完全に移行されたシステム

### 移行時の注意点

1. **並行稼働の維持**
   - 移行中も既存システムは完全に動作可能
   - 新システムは`main_new.py`で独立して起動
   - 問題発生時は即座に既存システムに戻せる

2. **段階的な機能追加**
   - 各フェーズで最小限の動作確認が可能
   - 機能は少しずつ追加していく
   - 既存にない機能は実装しない

3. **テストの並行実装**
   - 新規作成するコードには最初からテストを書く
   - ビジネスロジックは特に重点的にテスト

## 参考資料
- [LiveKit Agents Workflows Documentation](https://docs.livekit.io/agents/build/workflows/)
- [LiveKit Python Examples - Multi-Agent](https://github.com/livekit-examples/python-agents-examples/tree/main/multi-agent)
