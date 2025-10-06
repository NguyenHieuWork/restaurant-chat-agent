"""SessionManagerのテスト"""

import asyncio
import json
from datetime import datetime
from typing import cast
from unittest.mock import Mock, patch

import pytest
from livekit.agents import JobContext

from app.core.config import Settings
from app.core.models.call_session import ConversationState
from app.core.models.menu import MenuItem
from app.core.models.session import SessionUserData
from app.core.models.store import AiCallStore
from app.session.session_manager import SessionManager


@pytest.fixture
def mock_settings():
    """テスト用のSettings"""
    return Settings(
        app_name="test-app",
        livekit_url="ws://localhost:7880",
        livekit_api_key="test-key",
        livekit_api_secret="test-secret",
        dynamodb_table_name="test-table",
        deepgram_api_key="test-key",
        google_application_credentials="/path/to/test-credentials.json",
    )


@pytest.fixture
def mock_job_context_with_metadata():
    """メタデータ付きのJobContextモック"""
    mock_job = Mock()
    mock_job.metadata = json.dumps({"auth_store_id": "123"})

    mock_room = Mock()
    mock_room.name = "test-room"

    mock_ctx = Mock(spec=JobContext)
    mock_ctx.job = mock_job
    mock_ctx.room = mock_room

    return mock_ctx


@pytest.fixture
def mock_job_context_without_metadata():
    """メタデータなしのJobContextモック"""
    mock_job = Mock()
    mock_job.metadata = None

    mock_room = Mock()
    mock_room.name = "test-room"

    mock_ctx = Mock(spec=JobContext)
    mock_ctx.job = mock_job
    mock_ctx.room = mock_room

    return mock_ctx


@pytest.fixture
def mock_store_data():
    """テスト用の店舗データ"""
    return AiCallStore(
        auth_store_id=123,
        called_phone_number="+810000000004",
        forwarding_phone_number="+810000000005",
        store_name="テスト店舗",
        store_name_kana="テストテンポ",
        cooking_time=20,
        takeout_start_days_offset=0,
        takeout_end_days_offset=14,
        store_state="accepting",
        created_at="2025-01-01T00:00:00Z",
    )


@pytest.mark.asyncio
class TestSessionManager:
    """SessionManagerのテストクラス"""

    async def test_initialize_with_metadata(self, mock_settings, mock_job_context_with_metadata, mock_store_data):
        """メタデータからauth_store_idを取得して店舗情報を初期化"""
        # SessionManagerインスタンスを作成
        manager = SessionManager(mock_job_context_with_metadata, mock_settings)

        # モックの設定
        with patch.object(manager.store_repository, "get_store_by_id", return_value=mock_store_data) as mock_get_store:
            # メニューローダーをモック
            with patch("app.session.session_manager.MenuLoader") as mock_menu_loader_class:
                mock_menu_loader = Mock()
                mock_menu_loader.load_by_delivery_store_id.return_value = []
                mock_menu_loader_class.return_value = mock_menu_loader

                # 臨時営業時間ローダーをモック
                with patch("app.session.session_manager.TemporaryHoursLoader") as mock_temp_loader_class:
                    mock_temp_loader = Mock()
                    mock_temp_loader.load_by_delivery_store_id.return_value = []
                    mock_temp_loader_class.return_value = mock_temp_loader

                    # メニューアイテムローダーをモック
                    with patch("app.session.session_manager.MenuItemLoader") as mock_item_loader_class:
                        mock_item_loader = Mock()
                        # MenuItem オブジェクトを返すようにモックを設定
                        mock_menu_item = MenuItem(
                            id="item1",
                            delivery_store_id="cef1d889-d458-4c7e-9b79-38693f9225fc",
                            name="テスト商品",
                            takeout_price=1000,
                            takeout_tax_rate=8,
                        )
                        mock_item_loader.load_items_with_hierarchy.return_value = [mock_menu_item]
                        mock_item_loader_class.return_value = mock_item_loader

                        # 初期化を実行
                        userdata = await manager.initialize()

                        # アサーション
                        assert userdata.auth_store_id == 123
                        assert userdata.store_info.name == "テスト店舗"
                        assert userdata.store_info.phone_number == "+810000000005"
                        assert userdata.store_info.cooking_time_minutes == 20

                        # DynamoDBから正しいIDで取得されたことを確認
                        mock_get_store.assert_awaited_once_with(123)

    async def test_initialize_without_metadata(self, mock_settings, mock_job_context_without_metadata):
        """メタデータがない場合はエラー"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # 初期化を実行してエラーが発生することを確認
        with pytest.raises(RuntimeError, match="auth_store_id is required but not found in JobContext metadata"):
            await manager.initialize()

    async def test_initialize_with_invalid_metadata(self, mock_settings):
        """無効なメタデータの場合のテスト"""
        # 無効なJSONメタデータ
        mock_job = Mock()
        mock_job.metadata = "invalid json"

        mock_room = Mock()
        mock_room.name = "test-room"

        mock_ctx = Mock(spec=JobContext)
        mock_ctx.job = mock_job
        mock_ctx.room = mock_room

        manager = SessionManager(mock_ctx, mock_settings)

        # 初期化を実行してエラーが発生することを確認
        with pytest.raises(RuntimeError, match="Invalid auth_store_id in metadata"):
            await manager.initialize()

    async def test_initialize_store_not_found(self, mock_settings, mock_job_context_with_metadata):
        """DynamoDBに店舗が見つからない場合はエラー"""
        manager = SessionManager(mock_job_context_with_metadata, mock_settings)

        # 店舗が見つからない
        with patch.object(manager.store_repository, "get_store_by_id", return_value=None):
            # 初期化を実行してエラーが発生することを確認
            with pytest.raises(RuntimeError, match="Store not found for auth_store_id: 123"):
                await manager.initialize()

    async def test_initialize_dynamodb_error(self, mock_settings, mock_job_context_with_metadata):
        """DynamoDBエラー時はエラー"""
        manager = SessionManager(mock_job_context_with_metadata, mock_settings)

        # DynamoDBエラーを発生させる
        with patch.object(manager.store_repository, "get_store_by_id", side_effect=Exception("DynamoDB error")):
            # 初期化を実行してエラーが発生することを確認
            with pytest.raises(RuntimeError, match="Failed to get store data for auth_store_id 123"):
                await manager.initialize()

    async def test_conversation_state_determination(self, mock_settings, mock_job_context_without_metadata):
        """会話状態の判定テスト"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # userdataを手動で設定
        from app.core.models.common import TerminationReason

        manager.userdata = SessionUserData(session_id="test-session")

        # 各終了理由に対する会話状態を確認
        test_cases = [
            (TerminationReason.ORDER_COMPLETED, ConversationState.ORDER_COMPLETED),
            (TerminationReason.CONVERSATION_COMPLETED, ConversationState.CONVERSATION_COMPLETED),
            (TerminationReason.TRANSFER_COMPLETED, ConversationState.TRANSFERRED),
            (TerminationReason.INACTIVITY, ConversationState.INACTIVITY_TIMEOUT),
            (TerminationReason.TIMEOUT, ConversationState.GLOBAL_TIMEOUT),
            (TerminationReason.AGENT_ERROR, ConversationState.SYSTEM_ERROR),
            (TerminationReason.USER_HANGUP, ConversationState.USER_DISCONNECTED),
        ]

        for termination_reason, expected_state in test_cases:
            if manager.userdata is None:
                raise AssertionError("userdata should not be None")
            userdata = cast(SessionUserData, manager.userdata)
            userdata.set_termination_reason(termination_reason)
            state = manager._determine_conversation_state()
            assert state == expected_state

    async def test_session_end_saves_to_dynamodb(self, mock_settings, mock_job_context_without_metadata):
        """セッション終了時にDynamoDBに保存されることを確認"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # セッションを手動で設定

        manager.userdata = SessionUserData(session_id="test-session", auth_store_id=123)
        manager._session_start_time = datetime.now()
        await manager._on_session_start()

        # 会話履歴を追加
        await manager.on_conversation_update("ai", "こんにちは")
        await manager.on_conversation_update("customer", "注文したいです")

        # セッション終了処理
        with patch.object(manager.session_repository, "save_session", return_value=None) as mock_save_session:
            with patch.object(
                manager.session_repository, "save_conversation_history", return_value=None
            ) as mock_save_history:
                await manager._on_session_end()

                # セッションが保存されたことを確認
                mock_save_session.assert_awaited_once()
                saved_session = mock_save_session.await_args[0][0]
                assert saved_session.auth_store_id == 123

                # 会話履歴が保存されたことを確認
                assert mock_save_history.await_count == 2

    async def test_on_session_end_saves_customer_name(self, mock_settings, mock_job_context_without_metadata):
        """_on_session_endメソッドでcustomer_nameがCallSessionに設定されることを確認"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # セッションを手動で設定
        userdata = SessionUserData(session_id="test-session", auth_store_id=123)
        userdata.customer_name = "ヤマダタロウ"
        userdata.customer_name_confirmed = True
        manager.userdata = userdata
        manager._session_start_time = datetime.now()
        await manager._on_session_start()

        # セッション終了処理
        with patch.object(manager.session_repository, "save_session", return_value=None) as mock_save_session:
            with patch.object(manager.session_repository, "save_conversation_history", return_value=None):
                await manager._on_session_end()

                # CallSessionにcustomer_nameが設定されたことを確認
                mock_save_session.assert_awaited_once()
                saved_session = mock_save_session.await_args[0][0]
                assert saved_session.customer_name == "ヤマダタロウ"

    async def test_on_session_end_no_customer_name_when_not_confirmed(
        self, mock_settings, mock_job_context_without_metadata
    ):
        """customer_name_confirmedがFalseの場合はCallSessionに保存されないことを確認"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # セッションを手動で設定
        userdata = SessionUserData(session_id="test-session", auth_store_id=123)
        userdata.customer_name = "ヤマダタロウ"
        userdata.customer_name_confirmed = False  # 未確認
        manager.userdata = userdata
        manager._session_start_time = datetime.now()
        await manager._on_session_start()

        # セッション終了処理
        with patch.object(manager.session_repository, "save_session", return_value=None) as mock_save_session:
            with patch.object(manager.session_repository, "save_conversation_history", return_value=None):
                await manager._on_session_end()

                # CallSessionにcustomer_nameが設定されていないことを確認
                mock_save_session.assert_awaited_once()
                saved_session = mock_save_session.await_args[0][0]
                assert saved_session.customer_name is None

    async def test_slack_notification_includes_customer_name(self, mock_settings, mock_job_context_without_metadata):
        """Slack通知にcustomer_nameが含まれることを確認"""
        manager = SessionManager(mock_job_context_without_metadata, mock_settings)

        # セッションを手動で設定
        userdata = SessionUserData(session_id="test-session", auth_store_id=123)
        userdata.customer_name = "ヤマダタロウ"
        userdata.customer_name_confirmed = True
        manager.userdata = userdata
        userdata.order_confirmed = True
        userdata.store_info = Mock(name="テスト店舗")
        manager.userdata = userdata
        manager._session_start_time = datetime.now()
        await manager._on_session_start()

        # セッション終了処理
        with patch.object(manager.session_repository, "save_session", return_value=None):
            with patch.object(manager.session_repository, "save_conversation_history", return_value=None):
                with patch.object(
                    manager.slack_service, "send_test_order_notification", return_value=None
                ) as mock_slack:
                    await manager._on_session_end()

                    # 少し待ってSlack通知タスクが開始されるのを待つ
                    await asyncio.sleep(0.1)

                    # Slack通知メソッドが呼ばれ、userdataにcustomer_nameが含まれることを確認
                    mock_slack.assert_called_once()
                    userdata_arg = mock_slack.call_args[0][0]
                    assert userdata_arg.customer_name == "ヤマダタロウ"
