"""暫定的なSlack通知サービス（テスト用）"""

import logging

import httpx

from app.core.models.session import SessionUserData

logger = logging.getLogger(__name__)


class SlackNotificationService:
    """暫定的なSlack通知サービス（テスト用）

    TODO: この実装は音声認識テスト用の暫定実装です。
    正式な注文保存機能が実装された後は削除される予定です。
    """

    def __init__(self, webhook_url: str | None = None, channel_name: str | None = None):
        """
        Args:
            webhook_url: Slack Incoming Webhook URL
            channel_name: 通知先チャンネル名（オプション）
        """
        self.webhook_url = webhook_url
        self.channel_name = channel_name
        self.enabled = bool(webhook_url)

    async def send_test_order_notification(self, userdata: SessionUserData, store_name: str) -> None:
        """テスト用に注文内容をSlackに通知（エラーは無視）

        Args:
            userdata: セッションユーザーデータ
            store_name: 店舗名
        """
        if not self.enabled or not userdata.order_confirmed or not userdata.order_items:
            return

        try:
            message = self._format_test_message(userdata, store_name)

            payload = {"text": message, "mrkdwn": True}
            if self.channel_name:
                payload["channel"] = self.channel_name

            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(self.webhook_url, json=payload)

            logger.info(f"Test notification sent for session {userdata.session_id}")

        except Exception as e:
            # エラーは無視（テスト用なので）
            logger.debug(f"Failed to send test notification: {e}")

    def _format_test_message(self, userdata: SessionUserData, store_name: str) -> str:
        """テスト用メッセージをフォーマット"""
        items_text = []
        for item in userdata.order_items:
            item_line = f"・{item.item_name} × {item.quantity}"
            if item.options:
                for opt in item.options:
                    item_line += f"\n  └ {opt[1]} × {opt[3]}"
            items_text.append(item_line)

        # 注文者名前を取得（個人情報なので表示は慎重に）
        customer_name_display = ""
        if userdata.customer_name_confirmed and userdata.customer_name:
            customer_name_display = f"*注文者名:* {userdata.customer_name}\n"

        return f"""🧪 *[テスト] 注文内容確認*

*セッションID:* `{userdata.session_id}`
*店舗:* {store_name}
*発信番号:* {userdata.phone_number or "不明"}
{customer_name_display}*受取時間:* {userdata.order_datetime_display}

*注文内容:*
{chr(10).join(items_text)}

*合計金額:* ¥{userdata.total_amount:,}
"""
