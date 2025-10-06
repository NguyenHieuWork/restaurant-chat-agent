"""エージェントのcloseハンドラテスト"""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.agents.phone_order_agent import PhoneOrderAgent
from app.agents.router_agent import RouterAgent
from app.core.models.common import TerminationReason


@pytest.fixture
def mock_close_event():
    """CloseEventのモック"""
    event = Mock()
    event.reason = Mock()
    return event


@pytest.fixture
def mock_dependencies():
    """エージェントの依存関係のモック"""
    context = Mock()
    context.room = Mock()

    session_manager = Mock()
    session_manager.terminate = AsyncMock()
    session_manager.cached_menus = []
    session_manager.cached_temporary_hours = []
    session_manager.menu_item_cache_repository = Mock()
    session_manager.menu_item_cache_repository.get_all_items = Mock(return_value=[])
    session_manager.transfer_tools = Mock()

    userdata = Mock()
    userdata.termination_reason = None
    userdata.set_termination_reason = Mock()
    userdata.store_info = Mock(
        name="テスト店舗",
        cooking_time_minutes=15,
        system_time_minutes=10,
        takeout_start_days_offset=0,
        takeout_end_days_offset=30,
    )
    userdata.session_id = "test-session-id"

    settings = Mock()
    settings.deepgram_api_key = "test-key"
    settings.deepgram_model = "nova-2"
    settings.google_tts_voice_name = "ja-JP-Neural2-B"
    settings.livekit_tts_speed = 1.0
    settings.google_llm_model_phone_order_agent = "gemini-pro"
    settings.livekit_settings_phone_agent = ""

    return {
        "context": context,
        "session_manager": session_manager,
        "userdata": userdata,
        "settings": settings,
    }


class TestPhoneOrderAgentClose:
    """PhoneOrderAgentのcloseメソッドのテスト"""

    @pytest.mark.anyio
    async def test_close_with_user_hangup(self, mock_dependencies, mock_close_event):
        """ユーザー切断時の処理をテスト"""
        # CloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.PARTICIPANT_DISCONNECTED")

        # エージェントを作成
        agent = PhoneOrderAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されたことを確認
        mock_dependencies["userdata"].set_termination_reason.assert_called_once_with(TerminationReason.USER_HANGUP)

        # create_taskが呼ばれたことを確認
        assert len(created_tasks) == 1

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateが呼ばれたことを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()

    @pytest.mark.anyio
    async def test_close_with_error(self, mock_dependencies, mock_close_event):
        """エラー時の処理をテスト"""
        # CloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.ERROR")

        # エージェントを作成
        agent = PhoneOrderAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されたことを確認
        mock_dependencies["userdata"].set_termination_reason.assert_called_once_with(TerminationReason.AGENT_ERROR)

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateが呼ばれたことを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()

    @pytest.mark.anyio
    async def test_close_with_existing_termination_reason(self, mock_dependencies, mock_close_event):
        """既に終了理由が設定されている場合のテスト"""
        # 既に終了理由が設定されている
        mock_dependencies["userdata"].termination_reason = TerminationReason.ORDER_COMPLETED

        # CloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.PARTICIPANT_DISCONNECTED")

        # エージェントを作成
        agent = PhoneOrderAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されなかったことを確認（既に設定済みのため）
        mock_dependencies["userdata"].set_termination_reason.assert_not_called()

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateは呼ばれることを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()


class TestRouterAgentClose:
    """RouterAgentのcloseメソッドのテスト"""

    @pytest.mark.anyio
    async def test_close_with_user_hangup(self, mock_dependencies, mock_close_event):
        """ユーザー切断時の処理をテスト"""
        # CloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.PARTICIPANT_DISCONNECTED")

        # エージェントを作成
        agent = RouterAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されたことを確認
        mock_dependencies["userdata"].set_termination_reason.assert_called_once_with(TerminationReason.USER_HANGUP)

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateが呼ばれたことを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()

    @pytest.mark.anyio
    async def test_close_with_job_shutdown(self, mock_dependencies, mock_close_event):
        """ジョブシャットダウン時の処理をテスト"""
        # CloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.JOB_SHUTDOWN")

        # エージェントを作成
        agent = RouterAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されたことを確認
        mock_dependencies["userdata"].set_termination_reason.assert_called_once_with(TerminationReason.AGENT_ERROR)

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateが呼ばれたことを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()

    @pytest.mark.anyio
    async def test_close_with_unknown_reason(self, mock_dependencies, mock_close_event):
        """未知のCloseReasonの場合のテスト"""
        # 未知のCloseReasonを設定
        mock_close_event.reason.__str__ = Mock(return_value="CloseReason.UNKNOWN")

        # エージェントを作成
        agent = RouterAgent(**mock_dependencies)

        # asyncio.create_taskをモック
        created_tasks = []

        def mock_create_task(coro):
            task = Mock()
            created_tasks.append(coro)
            return task

        with patch("asyncio.create_task", side_effect=mock_create_task):
            # closeメソッドを実行
            agent.close(mock_close_event)

        # 終了理由が設定されなかったことを確認（マッピングにない）
        mock_dependencies["userdata"].set_termination_reason.assert_not_called()

        # 作成されたタスクを手動で実行
        await created_tasks[0]

        # terminateは呼ばれることを確認
        mock_dependencies["session_manager"].terminate.assert_called_once()
