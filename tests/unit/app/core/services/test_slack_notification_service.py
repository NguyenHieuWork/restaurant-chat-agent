"""SlackNotificationServiceのユニットテスト"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.models.menu import OrderItem
from app.core.models.session import SessionUserData
from app.core.services.slack_notification_service import SlackNotificationService


class TestSlackNotificationService:
    """SlackNotificationServiceのテストクラス"""

    def test_初期化_webhook_urlがNoneの場合(self):
        """webhook_urlがNoneの場合、enabledがFalseになること"""
        service = SlackNotificationService(webhook_url=None)
        assert service.enabled is False
        assert service.webhook_url is None
        assert service.channel_name is None

    def test_初期化_webhook_urlが設定されている場合(self):
        """webhook_urlが設定されている場合、enabledがTrueになること"""
        webhook_url = "https://hooks.slack.com/services/xxx/xxx/xxx"
        service = SlackNotificationService(webhook_url=webhook_url)
        assert service.enabled is True
        assert service.webhook_url == webhook_url

    def test_初期化_channel_nameが設定される(self):
        """channel_nameが正しく設定されること"""
        webhook_url = "https://hooks.slack.com/services/xxx/xxx/xxx"
        channel_name = "#test-channel"
        service = SlackNotificationService(webhook_url=webhook_url, channel_name=channel_name)
        assert service.channel_name == channel_name

    @pytest.mark.asyncio
    async def test_send_test_order_notification_enabledがFalseの場合(self):
        """enabledがFalseの場合、何も実行されないこと"""
        service = SlackNotificationService(webhook_url=None)
        userdata = MagicMock(spec=SessionUserData)

        with patch("httpx.AsyncClient") as mock_client:
            await service.send_test_order_notification(userdata, "テスト店舗")
            mock_client.assert_not_called()

    # TODO: test_send_test_order_notification_includes_customer_name
    # 通知メッセージにcustomer_nameが含まれることを確認
    # - userdata.customer_nameが設定されている場合、通知に含まれる
    # - userdata.customer_nameがNoneの場合、「名前なし」などのデフォルト値が使用される

    @pytest.mark.asyncio
    async def test_send_test_order_notification_order_confirmedがFalseの場合(self):
        """order_confirmedがFalseの場合、何も実行されないこと"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")
        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = False
        userdata.order_items = [MagicMock()]

        with patch("httpx.AsyncClient") as mock_client:
            await service.send_test_order_notification(userdata, "テスト店舗")
            mock_client.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_test_order_notification_order_itemsが空の場合(self):
        """order_itemsが空の場合、何も実行されないこと"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")
        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = True
        userdata.order_items = []

        with patch("httpx.AsyncClient") as mock_client:
            await service.send_test_order_notification(userdata, "テスト店舗")
            mock_client.assert_not_called()

    @pytest.mark.asyncio
    async def test_send_test_order_notification_正常な送信(self):
        """order_confirmedがTrueかつorder_itemsがある場合のみHTTPリクエストが送信されること"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        # テスト用のユーザーデータを作成
        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = True
        userdata.session_id = "test-session-123"
        userdata.phone_number = "+810000000002"
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1000

        # 商品データを作成
        order_item = MagicMock(spec=OrderItem)
        order_item.item_name = "唐揚げ弁当"
        order_item.quantity = 1
        order_item.options = []
        userdata.order_items = [order_item]

        # HTTPクライアントのモック
        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__.return_value = mock_client_instance

        with patch("httpx.AsyncClient", return_value=mock_client_instance):
            await service.send_test_order_notification(userdata, "テスト店舗")

            # HTTPリクエストが送信されたことを確認
            mock_client_instance.post.assert_called_once()
            args, kwargs = mock_client_instance.post.call_args
            assert args[0] == "https://hooks.slack.com/test"
            assert "json" in kwargs
            assert kwargs["json"]["mrkdwn"] is True

    @pytest.mark.asyncio
    async def test_send_test_order_notification_channel_name付き(self):
        """channel_nameが設定されている場合、payloadにchannelが含まれること"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test", channel_name="#test-channel")

        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = True
        userdata.order_items = [MagicMock(spec=OrderItem)]
        userdata.session_id = "test-123"
        userdata.phone_number = None
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1000
        userdata.order_items[0].item_name = "テスト商品"
        userdata.order_items[0].quantity = 1
        userdata.order_items[0].options = []

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__.return_value = mock_client_instance

        with patch("httpx.AsyncClient", return_value=mock_client_instance):
            await service.send_test_order_notification(userdata, "テスト店舗")

            # payloadにchannelが含まれることを確認
            args, kwargs = mock_client_instance.post.call_args
            assert "channel" in kwargs["json"]
            assert kwargs["json"]["channel"] == "#test-channel"

    @pytest.mark.asyncio
    async def test_send_test_order_notification_タイムアウト設定(self):
        """HTTPリクエストのタイムアウトが5秒に設定されていること"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = True
        userdata.session_id = "test-123"
        userdata.phone_number = "+810000000002"
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1000

        order_item = MagicMock(spec=OrderItem)
        order_item.item_name = "テスト商品"
        order_item.quantity = 1
        order_item.options = []
        userdata.order_items = [order_item]

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client_instance.__aenter__.return_value = mock_client_instance

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value = mock_client_instance

            await service.send_test_order_notification(userdata, "テスト店舗")

            # タイムアウトが5秒で設定されていることを確認
            mock_client_class.assert_called_once_with(timeout=5.0)

    @pytest.mark.asyncio
    async def test_send_test_order_notification_例外処理(self):
        """例外が発生してもエラーが伝播しないこと"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        userdata = MagicMock(spec=SessionUserData)
        userdata.order_confirmed = True
        userdata.order_items = [MagicMock(spec=OrderItem)]

        mock_client_instance = AsyncMock()
        mock_client_instance.post.side_effect = Exception("Network error")
        mock_client_instance.__aenter__.return_value = mock_client_instance

        with patch("httpx.AsyncClient", return_value=mock_client_instance):
            # 例外が発生してもエラーが伝播しないことを確認
            await service.send_test_order_notification(userdata, "テスト店舗")

    def test_format_test_message_基本フォーマット(self):
        """基本的なメッセージフォーマットが正しいこと"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        userdata = MagicMock(spec=SessionUserData)
        userdata.session_id = "test-123"
        userdata.phone_number = "+810000000002"
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1500

        order_item = MagicMock(spec=OrderItem)
        order_item.item_name = "ハンバーガー"
        order_item.quantity = 2
        order_item.options = []
        userdata.order_items = [order_item]

        message = service._format_test_message(userdata, "テスト店舗")

        # 必要な要素が含まれていることを確認
        assert "🧪 *[テスト] 注文内容確認*" in message
        assert "test-123" in message
        assert "テスト店舗" in message
        assert "+810000000002" in message
        assert "7月25日 18時00分" in message
        assert "ハンバーガー × 2" in message
        assert "¥1,500" in message

    def test_format_test_message_電話番号なし(self):
        """電話番号がNoneの場合、「不明」と表示されること"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        userdata = MagicMock(spec=SessionUserData)
        userdata.session_id = "test-123"
        userdata.phone_number = None
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1000
        userdata.order_items = [MagicMock(spec=OrderItem)]
        userdata.order_items[0].item_name = "商品"
        userdata.order_items[0].quantity = 1
        userdata.order_items[0].options = []

        message = service._format_test_message(userdata, "テスト店舗")

        assert "発信番号:* 不明" in message

    def test_format_test_message_オプション付き商品(self):
        """オプション付き商品の場合、インデントされて表示されること"""
        service = SlackNotificationService(webhook_url="https://hooks.slack.com/test")

        userdata = MagicMock(spec=SessionUserData)
        userdata.session_id = "test-123"
        userdata.phone_number = "+810000000002"
        userdata.order_datetime_display = "7月25日 18時00分"
        userdata.total_amount = 1200

        order_item = MagicMock(spec=OrderItem)
        order_item.item_name = "ハンバーガー"
        order_item.quantity = 1
        # オプション: (id, name, price, quantity)
        order_item.options = [("opt1", "チーズ", 100, 1), ("opt2", "レタス", 50, 2)]
        userdata.order_items = [order_item]

        message = service._format_test_message(userdata, "テスト店舗")

        # オプションがインデントされて表示されることを確認
        assert "・ハンバーガー × 1" in message
        assert "  └ チーズ × 1" in message
        assert "  └ レタス × 2" in message
