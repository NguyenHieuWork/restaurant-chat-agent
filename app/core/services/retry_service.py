"""リトライ管理サービス

リトライ回数の管理とリトライ上限判定を提供する
"""

import logging
from typing import Final

logger = logging.getLogger(__name__)


class RetryService:
    """リトライ管理のビジネスロジック"""

    DEFAULT_MAX_RETRIES: Final[int] = 5

    def __init__(self, max_retries: int | None = None):
        """
        Args:
            max_retries: 最大リトライ回数（デフォルト: 5）
        """
        self.max_retries = max_retries or self.DEFAULT_MAX_RETRIES

    def should_terminate(self, retry_count: int) -> bool:
        """リトライ上限に達したかを判定

        Args:
            retry_count: 現在のリトライ回数

        Returns:
            bool: リトライ上限に達した場合True
        """
        return retry_count >= self.max_retries

    def get_termination_message(self) -> str:
        """リトライ上限時の終了メッセージを取得

        Returns:
            str: 終了メッセージ
        """
        return (
            "申し訳ございません。お聞き取りが困難なためお電話を終了させていただきます。"
            "改めてお電話いただけますでしょうか。それでは、またのご利用をお待ちしております。"
            "ありがとうございました。"
        )

    def get_retry_message(self, retry_key: str, retry_count: int) -> str | None:
        """リトライ時のメッセージを取得

        Args:
            retry_key: リトライの種類
            retry_count: 現在のリトライ回数

        Returns:
            str | None: リトライメッセージ（必要ない場合はNone）
        """
        return "もう一度お聞かせください。"
