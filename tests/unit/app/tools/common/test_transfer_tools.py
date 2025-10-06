"""TransferToolsのユニットテスト"""

import asyncio
from unittest.mock import AsyncMock, Mock, patch

import pytest

from app.core.models.common import TerminationReason
from app.core.models.session import SessionUserData
from app.core.models.store import StoreInfo
from app.core.services.transfer_service import TransferService
from app.tools.common.transfer_tools import TransferTools


class TestTransferTools:
    """TransferToolsのテストクラス"""

    @pytest.fixture
    def mock_job_ctx(self):
        """JobContextのモック"""
        ctx = Mock()
        # transfer_sip_participantは通常のMockに（Futureを返すため）
        ctx.transfer_sip_participant = Mock()
        return ctx

    @pytest.fixture
    def mock_transfer_service(self):
        """TransferServiceのモック"""
        service = Mock(spec=TransferService)
        service.can_transfer_now = Mock(return_value=(True, ""))
        service.get_transfer_destination = Mock(return_value="tel:+810000000009")
        service.format_transfer_failure_message = Mock(return_value="転送エラーメッセージ")
        return service

    @pytest.fixture
    def mock_settings(self):
        """Settingsのモック"""
        settings = Mock()
        return settings

    @pytest.fixture
    def mock_store_info(self):
        """StoreInfoのモック"""
        return Mock(spec=StoreInfo)

    @pytest.fixture
    def mock_userdata(self):
        """SessionUserDataのモック"""
        userdata = Mock(spec=SessionUserData)
        userdata.participant_identity = "sip-participant-123"
        userdata.set_termination_reason = Mock()
        return userdata

    @pytest.fixture
    def mock_session(self):
        """Sessionのモック"""
        session = Mock()
        session.say = AsyncMock()
        return session

    @pytest.fixture
    def mock_ctx(self, mock_userdata):
        """Agentコンテキストのモック"""
        ctx = Mock()
        ctx.userdata = mock_userdata
        return ctx

    @pytest.fixture
    def transfer_tools(self, mock_job_ctx, mock_transfer_service, mock_settings, mock_store_info):
        """TransferToolsインスタンス"""
        return TransferTools(
            job_ctx=mock_job_ctx,
            transfer_service=mock_transfer_service,
            settings=mock_settings,
            store_info=mock_store_info,
            menus=[],
            temporary_hours=[],
        )

    @pytest.mark.asyncio
    async def test_transfer_to_store_success(
        self, transfer_tools, mock_ctx, mock_session, mock_transfer_service, mock_job_ctx, mock_userdata
    ):
        """正常な転送のテスト"""
        # 転送成功をシミュレート
        future = asyncio.Future()
        future.set_result(None)  # 正常終了
        mock_job_ctx.transfer_sip_participant.return_value = future

        # 転送実行
        await transfer_tools.transfer_to_store(mock_ctx, mock_session)

        # 検証
        # 転送可否確認が呼ばれたか
        mock_transfer_service.can_transfer_now.assert_called_once_with([], [])

        # 転送前メッセージが発話されたか
        mock_session.say.assert_called_with(
            "それではお繋ぎいたしますので少々お待ちください。", allow_interruptions=False
        )

        # 転送APIが呼ばれたか
        mock_job_ctx.transfer_sip_participant.assert_called_once_with(
            participant="sip-participant-123", transfer_to="tel:+810000000009", play_dialtone=True
        )

        # 転送成功として終了理由が設定されたか
        mock_userdata.set_termination_reason.assert_called_with(TerminationReason.TRANSFER_COMPLETED)

    @pytest.mark.asyncio
    async def test_transfer_to_store_not_allowed(self, transfer_tools, mock_ctx, mock_session, mock_transfer_service):
        """転送不可の場合のテスト"""
        # 転送不可を設定
        mock_transfer_service.can_transfer_now.return_value = (False, "営業時間外")
        mock_transfer_service.format_transfer_failure_message.return_value = "現在は営業時間外です"

        # 転送実行
        await transfer_tools.transfer_to_store(mock_ctx, mock_session)

        # エラーメッセージが発話されたか
        mock_session.say.assert_called_with("現在は営業時間外です", allow_interruptions=False)

        # エラーとして終了理由が設定されたか
        mock_ctx.userdata.set_termination_reason.assert_called_with(TerminationReason.AGENT_ERROR)

    @pytest.mark.asyncio
    async def test_transfer_to_store_no_participant_identity(
        self, transfer_tools, mock_ctx, mock_session, mock_userdata
    ):
        """参加者IDがない場合のテスト"""
        # participant_identityをNoneに設定
        mock_userdata.participant_identity = None

        # 転送実行
        await transfer_tools.transfer_to_store(mock_ctx, mock_session)

        # エラーメッセージが発話されたか
        expected_message = (
            "申し訳ございません。技術的な問題により、"
            "お繋ぎすることができません。恐れ入りますが、直接店舗にお電話ください。"
        )
        mock_session.say.assert_called_with(expected_message, allow_interruptions=False)

        # エラーとして終了理由が設定されたか
        mock_userdata.set_termination_reason.assert_called_with(TerminationReason.AGENT_ERROR)

    @pytest.mark.asyncio
    async def test_transfer_to_store_api_failure(
        self, transfer_tools, mock_ctx, mock_session, mock_job_ctx, mock_userdata
    ):
        """転送API失敗のテスト"""
        # 転送失敗をシミュレート
        future = asyncio.Future()
        future.set_exception(Exception("Transfer failed"))
        mock_job_ctx.transfer_sip_participant.return_value = future

        # 転送実行
        await transfer_tools.transfer_to_store(mock_ctx, mock_session)

        # エラーメッセージが発話されたか
        expected_message = (
            "申し訳ございません。転送中にエラーが発生しました。恐れ入りますが、直接店舗にお電話いただけますでしょうか。"
        )
        # 転送前メッセージとエラーメッセージの2回発話される
        assert mock_session.say.call_count == 2
        mock_session.say.assert_called_with(expected_message, allow_interruptions=False)

        # エラーとして終了理由が設定されたか
        mock_userdata.set_termination_reason.assert_called_with(TerminationReason.AGENT_ERROR)

    @pytest.mark.asyncio
    async def test_transfer_sip_participant_success(self, transfer_tools, mock_job_ctx, mock_userdata):
        """SIP参加者転送成功のテスト"""
        # 転送成功をシミュレート
        future = asyncio.Future()
        future.set_result(None)
        mock_job_ctx.transfer_sip_participant.return_value = future

        # 転送実行
        result = await transfer_tools._transfer_sip_participant(
            participant_identity="sip-123", phone_number="tel:+810000000009", userdata=mock_userdata
        )

        assert result is True
        mock_job_ctx.transfer_sip_participant.assert_called_once_with(
            participant="sip-123", transfer_to="tel:+810000000009", play_dialtone=True
        )

    @pytest.mark.asyncio
    async def test_transfer_sip_participant_no_identity(self, transfer_tools, mock_userdata):
        """参加者IDがない場合のSIP転送テスト"""
        result = await transfer_tools._transfer_sip_participant(
            participant_identity="", phone_number="tel:+815031111111", userdata=mock_userdata
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_transfer_sip_participant_no_api(self, transfer_tools, mock_job_ctx, mock_userdata):
        """転送APIが利用できない場合のテスト"""
        # transfer_sip_participant属性を削除
        delattr(mock_job_ctx, "transfer_sip_participant")

        result = await transfer_tools._transfer_sip_participant(
            participant_identity="sip-123", phone_number="tel:+810000000009", userdata=mock_userdata
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_transfer_sip_participant_exception(self, transfer_tools, mock_job_ctx, mock_userdata):
        """転送中の例外発生テスト"""
        # 例外をシミュレート
        future = asyncio.Future()
        future.set_exception(RuntimeError("Transfer error"))
        mock_job_ctx.transfer_sip_participant.return_value = future

        result = await transfer_tools._transfer_sip_participant(
            participant_identity="sip-123", phone_number="tel:+810000000009", userdata=mock_userdata
        )

        assert result is False

    @pytest.mark.asyncio
    async def test_transfer_sip_participant_timeout(self, transfer_tools, mock_job_ctx, mock_userdata):
        """転送タイムアウトのテスト"""
        # タイムアウトをシミュレート
        # Futureを作成するが、完了させない
        future = asyncio.Future()
        mock_job_ctx.transfer_sip_participant.return_value = future

        # 短いタイムアウトでテスト
        with patch("app.tools.common.transfer_tools.asyncio.wait_for") as mock_wait_for:
            mock_wait_for.side_effect = asyncio.TimeoutError()

            result = await transfer_tools._transfer_sip_participant(
                participant_identity="sip-123", phone_number="tel:+810000000009", userdata=mock_userdata
            )

            assert result is False

    @pytest.mark.asyncio
    async def test_transfer_to_store_with_menus_and_hours(
        self, mock_job_ctx, mock_transfer_service, mock_settings, mock_store_info, mock_ctx, mock_session
    ):
        """メニューと臨時営業時間を指定した転送テスト"""
        # メニューと臨時営業時間のモック
        mock_menus = [{"id": "menu-1"}]
        mock_temp_hours = [{"id": "hours-1"}]

        # 転送成功をシミュレート
        future = asyncio.Future()
        future.set_result(None)
        mock_job_ctx.transfer_sip_participant.return_value = future

        # メニューと臨時営業時間を指定してインスタンス作成
        transfer_tools = TransferTools(
            job_ctx=mock_job_ctx,
            transfer_service=mock_transfer_service,
            settings=mock_settings,
            store_info=mock_store_info,
            menus=mock_menus,
            temporary_hours=mock_temp_hours,
        )

        await transfer_tools.transfer_to_store(mock_ctx, mock_session)

        # メニューと臨時営業時間が渡されているか確認
        mock_transfer_service.can_transfer_now.assert_called_once_with(mock_menus, mock_temp_hours)

    def test_initialization(self, mock_job_ctx, mock_transfer_service, mock_settings, mock_store_info):
        """初期化のテスト"""
        menus = [{"id": "menu-1"}]
        temporary_hours = [{"id": "hours-1"}]

        tools = TransferTools(
            job_ctx=mock_job_ctx,
            transfer_service=mock_transfer_service,
            settings=mock_settings,
            store_info=mock_store_info,
            menus=menus,
            temporary_hours=temporary_hours,
        )

        assert tools.job_ctx == mock_job_ctx
        assert tools.transfer_service == mock_transfer_service
        assert tools.settings == mock_settings
        assert tools.store_info == mock_store_info
        assert tools.menus == menus
        assert tools.temporary_hours == temporary_hours
