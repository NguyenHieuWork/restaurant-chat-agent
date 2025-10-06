"""PhoneOrderAgentのテスト"""

import json
from datetime import datetime
from unittest.mock import Mock, patch

import pytest

from app.agents.base_agent import BaseRestaurantAgent
from app.agents.phone_order_agent import PhoneOrderAgent
from app.core.models.common import AgentType, TerminationReason
from app.core.models.menu import OrderItem
from app.core.models.order import OrderValidationResult, ValidatedOrderItem
from app.core.models.session import SessionUserData
from app.core.models.store import StoreInfo


@pytest.fixture
def mock_settings():
    """設定のモック"""
    settings = Mock()
    settings.deepgram_api_key = "test-deepgram-key"
    settings.deepgram_model = "nova-2-general"
    settings.google_tts_voice_name = "ja-JP-Standard-B"
    settings.livekit_tts_speed = 1.0
    settings.openai_api_key = "test-openai-key"
    settings.openai_model = "gpt-4"
    return settings


@pytest.fixture
def mock_store_info():
    """店舗情報のモック"""
    return StoreInfo(
        delivery_store_id="store-001",
        name="テスト飲食店",
        cooking_time_minutes=15,
        system_time_minutes=10,
        takeout_start_days_offset=0,
        takeout_end_days_offset=7,
    )


@pytest.fixture
def mock_userdata(mock_store_info):
    """ユーザーデータのモック"""
    userdata = SessionUserData(
        session_id="test-session-001",
        participant_identity="test-participant",
        phone_number="03-1234-5678",
        current_agent=AgentType.PHONE_ORDER,
        store_info=mock_store_info,
    )
    return userdata


@pytest.fixture
def mock_session():
    """セッションのモック"""
    session = Mock()
    session.say = Mock()
    return session


@pytest.fixture
def mock_session_manager():
    """SessionManagerのモック"""
    session_manager = Mock()
    # PhoneOrderAgentが期待する属性を追加
    session_manager.cached_menus = []
    session_manager.cached_temporary_hours = []

    # menu_item_cache_repositoryのモック
    mock_repository = Mock()
    mock_repository.get_all_items.return_value = []  # 空のリストを返す
    session_manager.menu_item_cache_repository = mock_repository

    return session_manager


@pytest.fixture
def phone_order_agent(mock_settings, mock_userdata, mock_session, mock_session_manager):
    """PhoneOrderAgentのインスタンス"""
    # 必要なモジュールをモック
    agent = PhoneOrderAgent(
        session_manager=mock_session_manager,
        userdata=mock_userdata,
        settings=mock_settings,
    )

    # SessionManagerにsessionを設定
    mock_session_manager.session = mock_session

    # _activityを設定してsessionプロパティが動作するようにする
    mock_activity = Mock()
    mock_activity.session = mock_session
    agent._activity = mock_activity

    return agent


class TestPhoneOrderAgent:
    """PhoneOrderAgentのテストクラス"""

    @pytest.mark.asyncio
    async def test_parse_order_items_success(self, phone_order_agent):
        """parse_order_itemsの正常系テスト"""
        # モックの設定
        mock_result = OrderValidationResult(
            success=True,
            items=[
                ValidatedOrderItem(
                    item_id="item-001",
                    item_name="鶏の唐揚げ弁当",
                    quantity=2,
                    unit_price=918,
                    total_price=1836,
                    options=[],
                )
            ],
            total_amount=1836,
            message="ご注文を確認しました。合計金額は1836円です。",
        )

        # OrderServiceのparse_user_order_itemsメソッドをモック
        phone_order_agent.order_service.parse_user_order_items = Mock(return_value=mock_result)

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.parse_order_items(
            mock_ctx,
            {
                "order_items": [
                    {
                        "item_name": "鶏の唐揚げ弁当",
                        "quantity": 2,
                        "options": [],
                    }
                ]
            },
        )

        # 検証
        assert result["success"] is True
        assert len(result["items"]) == 1
        assert result["items"][0]["item_name"] == "鶏の唐揚げ弁当"
        assert result["items"][0]["quantity"] == 2
        assert result["total_amount"] == 1836

    @pytest.mark.asyncio
    async def test_parse_order_items_failure(self, phone_order_agent):
        """parse_order_itemsのエラー系テスト"""
        # モックの設定
        mock_result = OrderValidationResult(
            success=False,
            message="申し訳ございません。幻の弁当という商品は取り扱いしておりません。",
            errors=["申し訳ございません。幻の弁当という商品は取り扱いしておりません。"],
            items=[],
            total_amount=0,
        )

        # OrderServiceのparse_user_order_itemsメソッドをモック
        phone_order_agent.order_service.parse_user_order_items = Mock(return_value=mock_result)

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.parse_order_items(
            mock_ctx,
            {
                "order_items": [
                    {
                        "item_name": "幻の弁当",
                        "quantity": 1,
                        "options": [],
                    }
                ]
            },
        )

        # 検証
        assert result["success"] is False
        assert "という商品は取り扱いしておりません" in result["message"]
        assert len(result["items"]) == 0

    @pytest.mark.asyncio
    async def test_save_order_items_success(self, phone_order_agent):
        """save_order_itemsの正常系テスト"""
        # テストデータ
        items_data = [
            {
                "item_id": "item-001",
                "item_name": "鶏の唐揚げ弁当",
                "quantity": 2,
                "unit_price": 918,
                "total_price": 1836,
                "options": [],
            }
        ]
        items_json = json.dumps(items_data)

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.save_order_items(mock_ctx, items_json, 1836)

        # 検証
        assert result["success"] is True
        assert "2品の商品を保存しました" in result["message"]
        assert phone_order_agent.userdata.total_amount == 1836
        assert len(phone_order_agent.userdata.order_items) == 1
        assert phone_order_agent.userdata.order_items[0].item_name == "鶏の唐揚げ弁当"

    @pytest.mark.asyncio
    async def test_save_order_items_with_options(self, phone_order_agent):
        """オプション付き商品のsave_order_itemsテスト"""
        # テストデータ
        items_data = [
            {
                "item_id": "item-001",
                "item_name": "鶏の唐揚げ弁当",
                "quantity": 1,
                "unit_price": 918,
                "total_price": 1026,
                "options": [
                    {
                        "option_id": "opt-001",
                        "option_name": "大盛り",
                        "option_price": 108,
                        "quantity": 1,
                    }
                ],
            }
        ]
        items_json = json.dumps(items_data)

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.save_order_items(mock_ctx, items_json, 1026)

        # 検証
        assert result["success"] is True
        assert phone_order_agent.userdata.total_amount == 1026
        assert len(phone_order_agent.userdata.order_items) == 1
        assert len(phone_order_agent.userdata.order_items[0].options) == 1
        assert phone_order_agent.userdata.order_items[0].options[0][1] == "大盛り"

    @pytest.mark.asyncio
    async def test_save_order_items_json_error(self, phone_order_agent):
        """save_order_itemsのJSONパースエラーテスト"""
        # 不正なJSON
        items_json = "invalid json"

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.save_order_items(mock_ctx, items_json, 0)

        # 検証
        assert result["success"] is False
        assert "注文商品の形式が不正です" in result["message"]

    @pytest.mark.asyncio
    async def test_confirm_order_success(self, phone_order_agent):
        """confirm_orderの正常系テスト（customer_name追加以前の互換性テスト）"""
        # 必要なデータを設定
        phone_order_agent.userdata.order_datetime = datetime.now()
        phone_order_agent.userdata.order_items = [
            OrderItem(
                item_id="item-001",
                item_name="鶏の唐揚げ弁当",
                item_kana_name="とりのからあげべんとう",
                quantity=1,
                unit_price=918,
            )
        ]
        # 名前確認も追加
        phone_order_agent.userdata.customer_name = "テストユーザー"
        phone_order_agent.userdata.customer_name_confirmed = True

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_order(mock_ctx)

        # 検証
        assert result["success"] is True
        assert result["message"] == "注文を確定しました"

    @pytest.mark.asyncio
    async def test_confirm_order_no_datetime(self, phone_order_agent):
        """confirm_orderの受取日時未設定エラーテスト"""
        # 受取日時を設定しない
        phone_order_agent.userdata.order_datetime = None

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_order(mock_ctx)

        # 検証
        assert result["success"] is False
        assert "受取日時が設定されていません" in result["message"]

    @pytest.mark.asyncio
    async def test_confirm_order_no_items(self, phone_order_agent):
        """confirm_orderの商品未設定エラーテスト"""
        # 受取日時のみ設定
        phone_order_agent.userdata.order_datetime = datetime.now()
        phone_order_agent.userdata.order_items = []

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_order(mock_ctx)

        # 検証
        assert result["success"] is False
        assert "注文商品が設定されていません" in result["message"]

    @pytest.mark.asyncio
    async def test_confirm_customer_name_success(self, phone_order_agent):
        """confirm_customer_nameの正常系テスト"""
        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_customer_name(
            mock_ctx,
            customer_utterance="やまだたろうです",
            interpreted_name_kana="ヤマダタロウ",
        )

        # 検証
        assert result["success"] is True
        assert result["name"] == "ヤマダタロウ"
        assert result["message"] == "ヤマダタロウ様でよろしいですか？"
        assert phone_order_agent.userdata.customer_name == "ヤマダタロウ"

    @pytest.mark.asyncio
    async def test_confirm_customer_name_empty_name(self, phone_order_agent):
        """confirm_customer_nameの空文字エラーテスト"""
        # RunContextのモックを作成
        mock_ctx = Mock()

        # 空文字のテスト
        result = await phone_order_agent.confirm_customer_name(
            mock_ctx,
            customer_utterance="",
            interpreted_name_kana="",
        )
        assert result["success"] is False
        assert "お名前を聞き取ることができませんでした" in result["message"]
        assert phone_order_agent.userdata.customer_name is None

        # 空白のみのテスト
        result = await phone_order_agent.confirm_customer_name(
            mock_ctx,
            customer_utterance="   ",
            interpreted_name_kana="   ",
        )
        assert result["success"] is False
        assert "お名前を聞き取ることができませんでした" in result["message"]
        assert phone_order_agent.userdata.customer_name is None

    @pytest.mark.asyncio
    async def test_confirm_customer_name_with_spaces(self, phone_order_agent):
        """スペースを含む名前の処理テスト"""
        # RunContextのモックを作成
        mock_ctx = Mock()

        result = await phone_order_agent.confirm_customer_name(
            mock_ctx,
            customer_utterance="やまだ たろうです",
            interpreted_name_kana="ヤマダ タロウ",
        )
        assert result["success"] is True
        assert result["name"] == "ヤマダ タロウ"
        assert result["message"] == "ヤマダ タロウ様でよろしいですか？"
        assert phone_order_agent.userdata.customer_name == "ヤマダ タロウ"

    @pytest.mark.asyncio
    async def test_save_customer_name_success(self, phone_order_agent):
        """save_customer_nameの正常系テスト"""
        # 事前に名前を設定
        phone_order_agent.userdata.customer_name = "ヤマダタロウ"
        assert phone_order_agent.userdata.customer_name_confirmed is False

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.save_customer_name(mock_ctx)

        # 検証
        assert result["success"] is True
        assert phone_order_agent.userdata.customer_name_confirmed is True

    @pytest.mark.asyncio
    async def test_save_customer_name_no_name_set(self, phone_order_agent):
        """save_customer_nameの名前未設定エラーテスト"""
        # customer_nameが設定されていない状態を確認
        assert phone_order_agent.userdata.customer_name is None

        # RunContextのモックを作成
        mock_ctx = Mock()

        # テスト実行
        result = await phone_order_agent.save_customer_name(mock_ctx)

        # 検証
        assert result["success"] is False
        assert result["message"] == "お名前が設定されていません。"
        assert phone_order_agent.userdata.customer_name_confirmed is False

    @pytest.mark.asyncio
    async def test_confirm_order_no_customer_name(self, phone_order_agent):
        """confirm_orderの名前未確認エラーテスト"""
        # 必要なデータを設定（名前確認以外）
        phone_order_agent.userdata.order_datetime = datetime.now()
        phone_order_agent.userdata.order_items = [
            OrderItem(
                item_id="item-001",
                item_name="鶏の唐揚げ弁当",
                item_kana_name="とりのからあげべんとう",
                quantity=1,
                unit_price=918,
            )
        ]
        # customer_name_confirmedはFalseのまま
        assert phone_order_agent.userdata.customer_name_confirmed is False

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_order(mock_ctx)

        # 検証
        assert result["success"] is False
        assert result["message"] == "お名前の確認が完了していません。"

    @pytest.mark.asyncio
    async def test_confirm_order_with_all_required_data(self, phone_order_agent):
        """confirm_orderの全データ揃った場合の正常系テスト"""
        # すべての必要データを設定
        phone_order_agent.userdata.order_datetime = datetime.now()
        phone_order_agent.userdata.order_items = [
            OrderItem(
                item_id="item-001",
                item_name="鶏の唐揚げ弁当",
                item_kana_name="とりのからあげべんとう",
                quantity=1,
                unit_price=918,
            )
        ]
        phone_order_agent.userdata.customer_name = "ヤマダタロウ"
        phone_order_agent.userdata.customer_name_confirmed = True

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # テスト実行
        result = await phone_order_agent.confirm_order(mock_ctx)

        # 検証
        assert result["success"] is True
        assert result["message"] == "注文を確定しました"
        assert phone_order_agent.userdata.order_confirmed is True

    @pytest.mark.asyncio
    async def test_customer_name_not_in_logs(self, phone_order_agent, caplog):
        """ログ出力に個人情報（名前）が含まれないことを確認"""
        import logging

        caplog.set_level(logging.INFO)

        # RunContextのモックを作成
        mock_ctx = Mock()

        # confirm_customer_nameのテスト
        await phone_order_agent.confirm_customer_name(
            mock_ctx,
            customer_utterance="やまだたろうです",
            interpreted_name_kana="ヤマダタロウ",
        )

        # save_customer_nameのテスト
        await phone_order_agent.save_customer_name(mock_ctx)

        # ログメッセージをチェック
        log_messages = [record.message for record in caplog.records]
        combined_logs = " ".join(log_messages)

        # 個人名がログに含まれていないことを確認
        assert "ヤマダタロウ" not in combined_logs
        assert "やまだたろう" not in combined_logs

        # ログに適切なメッセージが含まれていることを確認
        assert "confirm_customer_name called" in combined_logs
        assert "save_customer_name called" in combined_logs

    @pytest.mark.asyncio
    async def test_end_conversation_with_order(self, phone_order_agent):
        """注文ありでの会話終了テスト"""
        # 注文データを設定
        phone_order_agent.userdata.order_items = [
            OrderItem(
                item_id="item-001",
                item_name="鶏の唐揚げ弁当",
                item_kana_name="とりのからあげべんとう",
                quantity=1,
                unit_price=918,
            )
        ]

        # sessionプロパティをモック
        mock_session = Mock()

        async def mock_say(*args, **kwargs):
            return None

        mock_session.say = mock_say

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # BaseRestaurantAgentのend_callメソッドをモック（親クラスのメソッド呼び出しを避ける）
        with (
            patch.object(type(phone_order_agent), "session", new_callable=lambda: property(lambda self: mock_session)),
            patch.object(BaseRestaurantAgent, "end_call"),
        ):
            # テスト実行
            await phone_order_agent.end_call(mock_ctx, "ご注文ありがとうございました。")

        # 検証
        assert phone_order_agent.userdata.termination_reason == TerminationReason.ORDER_COMPLETED

    @pytest.mark.asyncio
    async def test_end_conversation_without_order(self, phone_order_agent):
        """注文なしでの会話終了テスト"""
        # 注文データなし
        phone_order_agent.userdata.order_items = []

        # sessionプロパティをモック
        mock_session = Mock()

        async def mock_say(*args, **kwargs):
            return None

        mock_session.say = mock_say

        # RunContextのモックを作成
        mock_ctx = Mock()
        mock_ctx.wait_for_playout = Mock()

        # BaseRestaurantAgentのend_callメソッドをモック（親クラスのメソッド呼び出しを避ける）
        with (
            patch.object(type(phone_order_agent), "session", new_callable=lambda: property(lambda self: mock_session)),
            patch.object(BaseRestaurantAgent, "end_call"),
        ):
            # テスト実行
            await phone_order_agent.end_call(mock_ctx, "ありがとうございました。")

        # 検証
        assert phone_order_agent.userdata.termination_reason == TerminationReason.CONVERSATION_COMPLETED
