# ADR-007: LiveKit Agents E2Eテストフレームワークとディレクトリ構造

## ステータス
承認済み

## コンテキスト

### 背景
現在のPhoneOrderAgentのテストは、主にモックベースのユニットテストで構成されている。これらのテストは個別の関数の動作を検証するには有効だが、以下の限界がある：

1. **実際の会話フローのテストができない**
   - LLMとの実際のやり取りをテストできない
   - 会話の文脈や状態遷移を検証できない
   - ユーザーの様々な入力パターンに対する応答をテストできない

2. **エージェントの統合的な振る舞いを検証できない**
   - function_toolの呼び出しタイミングや順序を検証できない
   - 複数のfunction_tool間の連携をテストできない
   - エラーハンドリングの実際の動作を確認できない

3. **プロンプトの変更による影響を検出できない**
   - プロンプトを変更した際の振る舞いの変化を検証できない
   - 期待される会話フローが維持されているか確認できない

4. **テスト構造の課題**
   - テストケースの増加に伴い、ファイルが肥大化
   - 異なる関心事のテストが混在
   - テストデータの重複や不整合のリスク

### LiveKit Agents 1.2の新機能
LiveKit Agents 1.2では、エージェントの振る舞いをより実践的にテストするための新機能が追加された：

1. **AgentSession.run()**
   - ユーザー入力をシミュレートし、エージェントの応答を取得
   - 実際のLLMとのやり取りを含む統合テストが可能

2. **RunResult.expect**
   - エージェントの処理中に発生したイベントのシーケンスを検証
   - function_callの呼び出し、メッセージの送信などを詳細に確認

3. **mock_tools()**
   - 特定のfunction_toolの実装をモックに置き換え
   - 外部依存（データベース、API等）を制御しながらエージェントの振る舞いをテスト

## 決定事項

### 1. AgentSessionベースのテストフレームワークの採用
LiveKit Agents 1.2のテスト機能を活用し、PhoneOrderAgentの会話フローと振る舞いを検証するテストフレームワークを導入する。

### 2. E2E専用ディレクトリの作成
E2Eテストを`tests/e2e/`ディレクトリに配置し、ユニットテストと明確に分離する。

### 3. 基底クラスの導入
共通のテストセットアップとヘルパーメソッドを提供する基底クラス`PhoneOrderAgentE2ETestBase`を導入する。

### 4. 既存のユニットテストとの併用
- ユニットテスト（`tests/unit/`）：個別の関数やサービスのロジックを検証
- E2Eテスト（`tests/e2e/`）：会話フローやエージェントの統合的な振る舞いを検証

### 5. CI/CDでの実行戦略
- ユニットテスト：全てのPRで実行
- E2Eテスト：重要なPRやリリース前に選択的に実行（コストと時間を考慮）

## アーキテクチャ設計

### ディレクトリ構造
```
tests/
├── e2e/
│   ├── base/
│   │   └── phone_order_agent_e2e_base.py  # 基底クラス
│   └── test_phone_order_agent_basic_flow.py  # 基本的な注文フローのテスト
└── unit/
    └── app/
        └── agents/
            └── test_phone_order_agent.py  # 既存のユニットテスト
```

### 基底クラスの設計
```python
# tests/e2e/base/phone_order_agent_e2e_base.py
from abc import ABC
from datetime import datetime, timedelta
from typing import List, Optional

from livekit.agents import AgentSession
from livekit.plugins import google

from app.agents.phone_order_agent import PhoneOrderAgent
from app.core.config import Settings, get_settings
from app.core.models.menu import MenuItem
from app.core.models.session import SessionUserData
from app.core.models.store import Menu, StoreInfo, TemporaryHours


class MockSessionManager:
    """テスト用のSessionManager"""
    
    def __init__(self, userdata, menus, temporary_hours, menu_items):
        self.userdata = userdata
        self.cached_menus = menus
        self.cached_temporary_hours = temporary_hours
        self.menu_item_cache_repository = MenuItemCacheRepository(menu_items=menu_items)
        self.transfer_tools = None
        self.conversation_history = []  # テスト検証用
    
    async def on_conversation_update(self, speaker, message):
        """会話履歴の更新（テスト検証用に保存）"""
        self.conversation_history.append({
            "speaker": speaker,
            "message": message,
            "timestamp": datetime.now()
        })
    
    async def terminate(self):
        """終了処理"""
        pass


class TestDataBuilder:
    """テストデータの構築を支援するビルダークラス"""
    
    @staticmethod
    def create_menu_with_hours(
        lunch_start="11:00", 
        lunch_end="14:00",
        dinner_start="17:00", 
        dinner_end="22:00"
    ) -> Menu:
        """営業時間を指定してメニューを作成"""
        # 実装
    
    @staticmethod
    def create_menu_item(
        name: str,
        price: int,
        tax_rate: int = 8,
        **kwargs
    ) -> MenuItem:
        """メニューアイテムを作成"""
        # 実装
    
    @staticmethod
    def create_closed_temporary_hours(days_from_today: int) -> TemporaryHours:
        """指定日数後の臨時休業を作成"""
        # 実装


class PhoneOrderAgentE2ETestBase(ABC):
    """E2Eテストの共通基底クラス"""
    
    @staticmethod
    async def create_agent_session(
        menus: List[Menu],
        temporary_hours: List[TemporaryHours],
        menu_items: List[MenuItem],
        store_info: StoreInfo,
        userdata: SessionUserData,
        settings: Optional[Settings] = None,
    ) -> tuple[AgentSession, PhoneOrderAgent, MockSessionManager]:
        """AgentSessionとPhoneOrderAgentを作成する共通メソッド"""
        if settings is None:
            settings = get_settings()
            
        # LLMの初期化
        llm = google.LLM(
            model=settings.google_llm_model_phone_order_agent,
            temperature=0.3,
            vertexai=True,
            location="global",
        )
        
        # AgentSessionの作成
        session = AgentSession(llm=llm)
        
        # MockSessionManagerの作成
        session_manager = MockSessionManager(
            userdata=userdata,
            menus=menus,
            temporary_hours=temporary_hours,
            menu_items=menu_items,
        )
        
        # PhoneOrderAgentの作成
        agent = PhoneOrderAgent(
            session_manager=session_manager,
            userdata=userdata,
            settings=settings,
        )
        
        # タイマーのモック化
        agent.start_session_timers = lambda: None
        
        return session, agent, session_manager
    
    @staticmethod
    def create_default_store_info() -> StoreInfo:
        """デフォルトの店舗情報を作成"""
        return StoreInfo(
            delivery_store_id="store-001",
            name="テスト飲食店",
            cooking_time_minutes=15,
            system_time_minutes=10,
            takeout_start_days_offset=0,
            takeout_end_days_offset=7,
        )
    
    @staticmethod
    def create_default_userdata(store_info: StoreInfo) -> SessionUserData:
        """デフォルトのユーザーデータを作成"""
        return SessionUserData(
            session_id="test-session-001",
            participant_identity="test-participant",
            phone_number="03-1234-5678",
            current_agent=AgentType.PHONE_ORDER,
            store_info=store_info,
        )
```

### 基本的なテストパターン
```python
@pytest.mark.asyncio
async def test_complete_order_flow(self):
    """完全な注文フローのテスト"""
    # テストデータの準備
    store_info = self.create_default_store_info()
    userdata = self.create_default_userdata(store_info)
    menu_items = [
        TestDataBuilder.create_menu_item("唐揚げ弁当", 1000),
        TestDataBuilder.create_menu_item("焼肉弁当", 1200),
    ]
    menus = [TestDataBuilder.create_menu_with_hours()]
    temporary_hours = []
    
    # エージェントセッションの作成
    session, agent, session_manager = await self.create_agent_session(
        menus=menus,
        temporary_hours=temporary_hours,
        menu_items=menu_items,
        store_info=store_info,
        userdata=userdata,
    )
    
    async with session:
        await session.start(agent)
        
        # 受取時間の指定
        result = await session.run("明日の12時でお願いします")
        result.expect.next_event().is_function_call(
            name="interpret_and_validate_pickup_time"
        )
        result.expect.next_event().is_message(role="assistant")
        
        # 商品の注文
        result = await session.run("唐揚げ弁当を2つください")
        result.expect.next_event().is_function_call(
            name="parse_order_items"
        )
        
        # 最終確認
        result = await session.run("はい、お願いします")
        result.expect.contains_function_call("confirm_order")
```

## メリット・デメリット

### メリット
1. **実際の会話フローの検証**
   - LLMの実際の応答を含めたエンドツーエンドのテストが可能
   - ユーザーの多様な入力パターンに対する振る舞いを確認できる

2. **保守性の向上**
   - E2Eテストとユニットテストの明確な分離
   - 基底クラスによる共通処理の統一
   - テストデータビルダーによるデータ作成の簡素化

3. **統合的なテスト**
   - 複数のfunction_tool間の連携を実際の会話フローで検証
   - エラーハンドリングやリトライ処理の動作を確認

4. **リグレッションの防止**
   - プロンプトやエージェントロジックの変更による意図しない動作変更を検出
   - 重要な会話フローが維持されていることを保証

### デメリット
1. **実行時間の増加**
   - LLMの推論時間により、テストの実行が遅くなる
   - CI/CDパイプラインの実行時間が延びる

2. **LLMコストの発生**
   - テスト実行ごとにLLM APIの利用料金が発生
   - 頻繁なテスト実行によるコスト増加

3. **テストの非決定性**
   - LLMの出力は完全に決定的ではないため、稀にテストが失敗する可能性
   - temperature=0でも完全な再現性は保証されない

## リスクと対策

### リスク1: テストの不安定性
- **リスク**: LLMの非決定的な出力によりテストが不安定になる
- **対策**: 
  - temperature=0.3以下の使用
  - 重要なアサーションには柔軟性を持たせる
  - イベントの順序に依存しないテストの設計

### リスク2: コストの増大
- **リスク**: 頻繁なテスト実行によるLLMコストの増加
- **対策**:
  - CI/CDでは選択的にE2Eテストを実行
  - 重要なフローのみE2Eテストを適用
  - ローカル開発では必要に応じて実行

### リスク3: 基底クラスの肥大化
- **リスク**: 共通処理を基底クラスに追加し続けて複雑化
- **対策**:
  - 基底クラスは最小限の共通処理のみ
  - 特定用途のヘルパークラスを別途作成
  - Compositionパターンの活用

## 実装計画

### フェーズ1: 基盤構築（完了）
1. E2Eテスト用ディレクトリ構造の作成
2. 基底クラス`PhoneOrderAgentE2ETestBase`の実装
3. `MockSessionManager`と`TestDataBuilder`の実装

### フェーズ2: 基本フローテストの実装（完了）
1. `test_phone_order_agent_basic_flow.py`の実装
2. 完全な注文フローのテスト作成
3. CI設定の更新（E2Eテストの選択的実行）

### フェーズ3: 拡張（継続的）
1. 必要に応じて新しいテストファイルを追加
2. エラーケースやエッジケースのテスト追加
3. パフォーマンステストの検討

## 今後の拡張可能性

必要に応じて以下のようなテストファイルを追加できる：
- `test_phone_order_agent_pickup_time.py`: 受取時間のバリエーション
- `test_phone_order_agent_business_hours.py`: 営業時間関連
- `test_phone_order_agent_menu_items.py`: 商品関連の複雑なケース
- `test_phone_order_agent_error_cases.py`: エラーケースの網羅的テスト

## 参考資料
- LiveKit Agents 1.2 ドキュメント
- エージェント実装: `app/agents/phone_order_agent.py`
- E2Eテストシナリオ: `docs/test/e2e/restaurant_phone_agent_order.md`
- 実装済みテスト: `tests/e2e/test_phone_order_agent_basic_flow.py`