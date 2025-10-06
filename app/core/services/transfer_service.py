from datetime import datetime
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.models.store import Menu, StoreInfo, TemporaryHours

if TYPE_CHECKING:
    from app.core.services.business_hours_calculator import BusinessHoursCalculator


class TransferService:
    """転送に関するビジネスロジック"""

    def __init__(
        self,
        settings: Settings,
        store_info: StoreInfo,
        business_hours_calculator: "BusinessHoursCalculator",
    ):
        self.settings = settings
        self.store_info = store_info
        self.business_hours_calculator = business_hours_calculator

    def can_transfer_now(
        self, menus: list["Menu"] | None = None, temporary_hours: list["TemporaryHours"] | None = None
    ) -> tuple[bool, str]:
        """現在転送可能かどうかを判定

        Returns:
            (転送可否, 理由メッセージ)
        """
        # 転送先電話番号の確認（DynamoDBから取得した店舗情報を使用）
        if not self.store_info.phone_number:
            return False, "転送先電話番号が設定されていません"

        # 現在時刻（日本時間）
        jst = ZoneInfo("Asia/Tokyo")
        now = datetime.now(jst)

        # business_hours_calculatorが必須
        if self.business_hours_calculator is None:
            raise ValueError("BusinessHoursCalculator is required for transfer service")

        # 営業時間の確認（business_hours_calculatorを使用）
        # 現在の営業時間を計算

        # メニューと臨時営業時間を使用
        if menus is None:
            menus = []
        if temporary_hours is None:
            temporary_hours = []

        # 営業時間を計算
        business_hours = self.business_hours_calculator.calculate_business_hours(menus, temporary_hours, now.date())

        if business_hours is None:
            return False, "本日は休業日のため、転送できません"

        # 現在時刻が営業時間内かチェック
        current_time_str = now.strftime("%H:%M")
        is_open = False
        for period in business_hours.periods:
            if period.start_time <= current_time_str <= period.end_time:
                is_open = True
                break

        if not is_open:
            return False, "現在は営業時間外のため、転送できません"

        return True, ""

    def get_transfer_destination(self) -> str:
        """転送先電話番号を取得

        Returns:
            転送先電話番号（tel:プレフィックス付き）
        """
        # DynamoDBから取得した店舗情報の電話番号を使用（+を含む）
        phone_number = self.store_info.phone_number

        # LiveKit APIに渡す形式に変換
        return f"tel:{phone_number}"

    def format_transfer_message(self) -> str:
        """転送時のメッセージを生成

        Returns:
            ユーザーに伝える転送メッセージ
        """
        return "それでは店舗にお繋ぎいたします。少々お待ちください。"

    def format_transfer_failure_message(self, reason: str) -> str:
        """転送失敗時のメッセージを生成

        Args:
            reason: 転送失敗の理由

        Returns:
            ユーザーに伝えるエラーメッセージ
        """
        if "営業時間外" in reason:
            return (
                "申し訳ございません。現在は営業時間外のため、"
                "お繋ぎすることができません。営業時間内に改めてお電話ください。"
            )
        elif "臨時休業" in reason:
            return "申し訳ございません。本日は臨時休業のため、お繋ぎすることができません。"
        else:
            return (
                "申し訳ございません。技術的な問題により、"
                "お繋ぎすることができません。恐れ入りますが、直接店舗にお電話ください。"
            )
