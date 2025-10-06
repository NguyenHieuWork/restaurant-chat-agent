"""RouterAgentのユニットテスト"""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.agents.base_agent import BaseRestaurantAgent
from app.agents.router_agent import RouterAgent
from app.core.models.common import AgentType, TerminationReason
from app.core.models.session import SessionUserData
from app.core.models.store import StoreInfo


class TestRouterAgent:
    """RouterAgentのテストクラス"""

    @pytest.fixture
    def mock_settings(self):
        """設定のモック"""
        settings = Mock()
        settings.deepgram_api_key = "test-deepgram-key"
        settings.deepgram_model = "nova-2-general"
        settings.google_tts_voice_name = "ja-JP-Standard-B"
        settings.google_llm_model_router_agent = "gemini-2.5-flash"
        return settings

    @pytest.fixture
    def mock_store_info(self):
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
    def mock_userdata(self, mock_store_info):
        """ユーザーデータのモック"""
        userdata = SessionUserData(
            session_id="test-session-001",
            participant_identity="test-participant",
            phone_number="03-1234-5678",
            current_agent=AgentType.ROUTER,
            store_info=mock_store_info,
        )
        return userdata

    @pytest.fixture
    def mock_session(self):
        """セッションのモック"""
        session = Mock()
        session.say = AsyncMock()
        session.on = Mock()
        return session

    @pytest.fixture
    def mock_session_manager(self):
        """SessionManagerのモック"""
        session_manager = Mock()
        session_manager.cached_menus = []
        session_manager.cached_temporary_hours = []
        session_manager.menu_item_cache_repository = Mock()
        session_manager.transfer_tools = Mock()
        session_manager.transfer_tools.transfer_to_store = AsyncMock()
        return session_manager

    @pytest.fixture
    def router_agent(self, mock_settings, mock_userdata, mock_session, mock_session_manager):
        """RouterAgentのインスタンス"""
        # RouterAgentのインスタンスを作成
        agent = RouterAgent(
            session_manager=mock_session_manager,
            userdata=mock_userdata,
            settings=mock_settings,
        )

        # セッション関連のメソッドをモック
        # sessionプロパティをモック
        mock_session = Mock()

        async def mock_say(*args, **kwargs):
            return None

        mock_session.say = mock_say
        mock_session.on = Mock()

        # BaseRestaurantAgentのstart_session_timersメソッドをモック
        agent.start_session_timers = AsyncMock()  # type: ignore[assignment]

        with patch.object(type(agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            agent._mocked_session = mock_session  # type: ignore[attr-defined]

        return agent

    def test_initialization(self, router_agent):
        """初期化のテスト"""
        assert router_agent.agent_type == AgentType.ROUTER
        assert router_agent.userdata.current_agent == AgentType.ROUTER

    def test_get_agent_type(self, router_agent):
        """エージェントタイプの取得"""
        assert router_agent._get_agent_type() == AgentType.ROUTER

    def test_create_stt(self, router_agent):
        """STT作成のテスト - 現在の実装ではスキップ"""
        # RouterAgentには_create_sttメソッドが存在しない
        pass

    def test_create_tts(self, router_agent):
        """TTS作成のテスト - 現在の実装ではスキップ"""
        # RouterAgentには_create_ttsメソッドが存在しない
        pass

    def test_create_llm(self, router_agent):
        """LLM作成のテスト - 現在の実装ではスキップ"""
        # RouterAgentには_create_llmメソッドが存在しない
        pass

    def test_get_initial_prompt(self, router_agent):
        """初期プロンプトの取得"""
        prompt = router_agent._get_initial_prompt()

        # 店舗名が含まれているか確認
        assert "テスト飲食店" in prompt
        assert "電話注文受付AIアシスタント" in prompt
        assert "route_to_phone_order_agent" in prompt
        assert "transfer_to_store" in prompt

    @pytest.mark.asyncio
    async def test_on_enter(self, router_agent):
        """エージェント開始時の処理"""
        # モックセッションを設定
        mock_session = Mock()
        mock_session.say = AsyncMock()
        mock_session.on = Mock()

        # sessionプロパティをモック
        with patch.object(type(router_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            await router_agent.on_enter()

        # start_session_timersが呼ばれたか
        router_agent.start_session_timers.assert_called_once()

        # 挨拶が発話されたか
        expected_greeting = (
            "お電話ありがとうございます！テスト飲食店の電話注文受付AIアシスタントです。"
            "この通話内容は、サービスの品質向上と、より正確な情報提供のため利用させていただきます。"
            "ご了承ください。お客様のご用件は、テスト飲食店へのテイクアウト注文でよろしいでしょうか？"
        )
        mock_session.say.assert_called_with(expected_greeting, allow_interruptions=False)

        # closeイベントがリッスンされたか
        mock_session.on.assert_called_with("close", router_agent.close)

    @pytest.mark.asyncio
    async def test_route_to_order_agent(self, router_agent):
        """電話注文エージェントへのルーティング"""
        with patch("app.agents.router_agent.PhoneOrderAgent") as mock_phone_order_agent:
            mock_agent_instance = Mock()
            mock_phone_order_agent.return_value = mock_agent_instance

            # RunContextのモックを作成
            mock_ctx = Mock()

            result = await router_agent.route_to_order_agent(mock_ctx)

            # エージェントタイプが更新されたか
            assert router_agent.userdata.current_agent == AgentType.PHONE_ORDER

            # PhoneOrderAgentが作成されたか
            mock_phone_order_agent.assert_called_once_with(
                session_manager=router_agent.session_manager,
                userdata=router_agent.userdata,
                settings=router_agent.settings,
            )

            assert result == mock_agent_instance

    @pytest.mark.asyncio
    async def test_end_call_with_message(self, router_agent):
        """メッセージ付きの通話終了"""
        # モックセッションを設定
        mock_session = Mock()

        mock_session.say = AsyncMock()

        # sessionプロパティをモック
        with (
            patch.object(type(router_agent), "session", new_callable=lambda: property(lambda self: mock_session)),
            patch.object(BaseRestaurantAgent, "end_call"),
        ):
            # RunContextのモックを作成
            mock_ctx = Mock()
            mock_ctx.wait_for_playout = AsyncMock()

            await router_agent.end_call(mock_ctx, "ありがとうございました。")

        # メッセージが発話されたか
        mock_session.say.assert_called_with("ありがとうございました。", allow_interruptions=False)

        # 終了理由が設定されたか
        assert router_agent.userdata.termination_reason == TerminationReason.CONVERSATION_COMPLETED

    @pytest.mark.asyncio
    async def test_end_call_without_message(self, router_agent):
        """メッセージなしの通話終了"""
        # モックセッションを設定
        mock_session = Mock()

        mock_session.say = AsyncMock()

        # sessionプロパティをモック
        with (
            patch.object(type(router_agent), "session", new_callable=lambda: property(lambda self: mock_session)),
            patch.object(BaseRestaurantAgent, "end_call"),
        ):
            # RunContextのモックを作成
            mock_ctx = Mock()
            mock_ctx.wait_for_playout = AsyncMock()

            await router_agent.end_call(mock_ctx, "")

        # メッセージが発話されていないか
        mock_session.say.assert_not_called()

        # 終了理由が設定されたか
        assert router_agent.userdata.termination_reason == TerminationReason.CONVERSATION_COMPLETED

    @pytest.mark.asyncio
    async def test_transfer_to_store_success(self, router_agent, mock_session_manager):
        """店舗への転送成功"""
        # モックセッションを設定
        mock_session = router_agent._mocked_session

        # sessionプロパティをモックして転送を実行
        with patch.object(type(router_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()

            await router_agent.transfer_to_store(mock_ctx)

        # 転送ツールのtransfer_to_storeが呼ばれたか
        mock_session_manager.transfer_tools.transfer_to_store.assert_called_once_with(
            router_agent, session=mock_session
        )

    @pytest.mark.asyncio
    async def test_transfer_to_store_no_tools(self, router_agent, mock_session_manager):
        """転送ツールが初期化されていない場合"""
        # transfer_toolsをNoneに設定
        mock_session_manager.transfer_tools = None

        # RunContextのモックを作成
        mock_ctx = Mock()

        await router_agent.transfer_to_store(mock_ctx)

        # エラーとして終了理由が設定されたか
        assert router_agent.userdata.termination_reason == TerminationReason.AGENT_ERROR

    def test_close_event(self, router_agent):
        """クローズイベントの処理"""
        # asyncio.create_taskをモック
        with patch("asyncio.create_task") as mock_create_task:
            mock_event = Mock()
            mock_event.reason = Mock()
            mock_event.reason.__str__ = Mock(return_value="CloseReason.PARTICIPANT_DISCONNECTED")

            router_agent.close(mock_event)

            # create_taskが呼ばれたことを確認
            mock_create_task.assert_called_once()
