"""BaseRestaurantAgentのfunction_toolメソッドのユニットテスト"""

from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.agents.base_agent import BaseRestaurantAgent
from app.core.models.common import AgentType, TerminationReason
from app.core.models.session import SessionUserData
from app.core.models.store import StoreInfo
from app.core.services.retry_service import RetryService


class ConcreteAgent(BaseRestaurantAgent):
    """テスト用の具体的なエージェント実装"""

    def _get_agent_type(self) -> AgentType:
        return AgentType.ROUTER

    def _create_stt(self):
        return Mock()

    def _create_tts(self):
        return Mock()

    def _create_llm(self):
        return Mock()

    def _get_initial_prompt(self) -> str:
        return "Test prompt"


class TestBaseAgentFunctionTools:
    """BaseRestaurantAgentのfunction_toolメソッドのテストクラス"""

    @pytest.fixture
    def mock_settings(self):
        """設定のモック"""
        settings = Mock()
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
        userdata = Mock(spec=SessionUserData)
        userdata.session_id = "test-session-001"
        userdata.increment_retry = AsyncMock(return_value=1)
        userdata.set_conversation_completed = AsyncMock()
        userdata.set_termination_reason = Mock()
        userdata.store_info = mock_store_info
        return userdata

    @pytest.fixture
    def mock_session_manager(self):
        """SessionManagerのモック"""
        session_manager = Mock()
        return session_manager

    @pytest.fixture
    def mock_retry_service(self):
        """RetryServiceのモック"""
        service = Mock(spec=RetryService)
        service.should_terminate = Mock(return_value=False)
        service.get_termination_message = Mock(return_value="リトライ上限に達しました。")
        service.max_retries = 5
        return service

    @pytest.fixture
    def base_agent(self, mock_settings, mock_userdata, mock_session_manager, mock_retry_service):
        """ConcreteAgentのインスタンス"""
        with patch("app.agents.base_agent.RetryService", return_value=mock_retry_service):
            agent = ConcreteAgent(
                session_manager=mock_session_manager,
                userdata=mock_userdata,
                settings=mock_settings,
            )
            agent.retry_service = mock_retry_service

            # sessionプロパティのモック
            mock_session = Mock()
            mock_session.say = AsyncMock()
            mock_session.current_speech = None

            # loggerのモック
            agent.logger = Mock()

            return agent

    @pytest.mark.asyncio
    async def test_check_and_increment_retry_success(self, base_agent, mock_userdata, mock_retry_service):
        """リトライチェック成功のテスト"""
        # リトライ上限に達していない
        mock_retry_service.should_terminate.return_value = False

        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.say = AsyncMock()

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            await base_agent.check_and_increment_retry(mock_ctx, "general", "もう一度お願いします")

        # リトライ回数が増加されたか
        mock_userdata.increment_retry.assert_called_once_with("general")

        # リトライメッセージが発話されたか
        mock_session.say.assert_called_once_with("もう一度お願いします")

        # 終了理由が設定されていないか
        mock_userdata.set_termination_reason.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_and_increment_retry_limit_reached(self, base_agent, mock_userdata, mock_retry_service):
        """リトライ上限到達のテスト"""
        # リトライ上限に達した
        mock_userdata.increment_retry.return_value = 5
        mock_retry_service.should_terminate.return_value = True

        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.say = AsyncMock()

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            await base_agent.check_and_increment_retry(mock_ctx, "general", "もう一度お願いします")

        # リトライ回数が増加されたか
        mock_userdata.increment_retry.assert_called_once_with("general")

        # 終了メッセージが発話されたか
        mock_session.say.assert_called_once_with("リトライ上限に達しました。")

        # 終了理由が設定されたか
        mock_userdata.set_termination_reason.assert_called_once_with(TerminationReason.RETRY_LIMIT_EXCEEDED)

    @pytest.mark.asyncio
    async def test_check_and_increment_retry_with_custom_message(self, base_agent, mock_userdata, mock_retry_service):
        """カスタムリトライメッセージのテスト"""
        # リトライ上限に達していない
        mock_retry_service.should_terminate.return_value = False

        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.say = AsyncMock()

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            await base_agent.check_and_increment_retry(mock_ctx, "order_items", "商品名をもう一度お願いします")

        # 引数で渡されたメッセージが発話されたか
        mock_session.say.assert_called_once_with("商品名をもう一度お願いします")

    @pytest.mark.asyncio
    async def test_check_and_increment_retry_exception(self, base_agent, mock_userdata):
        """リトライチェック中の例外処理"""
        # increment_retryで例外を発生させる
        mock_userdata.increment_retry.side_effect = Exception("Test error")

        # RunContextのモックを作成
        mock_ctx = Mock()
        # エラーが発生してもクラッシュしないことを確認
        await base_agent.check_and_increment_retry(mock_ctx, "general", "もう一度お願いします")

        # ログにエラーが記録されたか
        base_agent.logger.error.assert_called()

    @pytest.mark.asyncio
    async def test_end_call_success(self, base_agent, mock_userdata):
        """通話終了成功のテスト"""
        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.current_speech = None

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            mock_ctx.wait_for_playout = AsyncMock()
            await base_agent.end_call(mock_ctx)

        # 会話完了フラグが設定されたか
        mock_userdata.set_conversation_completed.assert_called_once_with(True)

        # ログに記録されたか
        base_agent.logger.info.assert_called_with("会話を完了しました")

    @pytest.mark.asyncio
    async def test_end_call_with_current_speech(self, base_agent, mock_userdata):
        """発話中の通話終了テスト"""
        # 現在の発話をモック
        mock_speech = Mock()
        mock_speech.wait_for_playout = AsyncMock()

        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.current_speech = mock_speech

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            mock_ctx.wait_for_playout = AsyncMock()
            await base_agent.end_call(mock_ctx)

        # RunContextのwait_for_playoutが呼ばれたか
        mock_ctx.wait_for_playout.assert_called_once()

        # 会話完了フラグが設定されたか
        mock_userdata.set_conversation_completed.assert_called_once_with(True)

    @pytest.mark.asyncio
    async def test_end_call_exception_handling(self, base_agent, mock_userdata):
        """通話終了時の例外処理"""
        # set_conversation_completedで例外を発生させる
        mock_userdata.set_conversation_completed.side_effect = [Exception("Test error"), None]

        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.current_speech = None

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            mock_ctx.wait_for_playout = AsyncMock()
            await base_agent.end_call(mock_ctx)

        # エラーログが記録されたか
        base_agent.logger.error.assert_called()

        # エラーでも会話完了フラグの設定を試みたか（2回呼ばれる）
        assert mock_userdata.set_conversation_completed.call_count == 2

    @pytest.mark.asyncio
    async def test_end_call_speech_wait_exception(self, base_agent, mock_userdata):
        """発話待機中の例外処理"""
        # sessionプロパティをモック
        mock_session = Mock()
        mock_session.current_speech = None  # RunContextが使用されるため関係なし

        with patch.object(type(base_agent), "session", new_callable=lambda: property(lambda self: mock_session)):
            # RunContextのモックを作成
            mock_ctx = Mock()
            # wait_for_playoutで例外を発生させる
            mock_ctx.wait_for_playout = AsyncMock(side_effect=Exception("Speech error"))
            await base_agent.end_call(mock_ctx)

        # エラーログが記録されたか
        base_agent.logger.error.assert_called()

        # エラーでも会話完了フラグが設定されたか
        mock_userdata.set_conversation_completed.assert_called_with(True)
