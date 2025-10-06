"""TransferServiceのテスト"""

from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.core.models.enums import DayOfWeek
from app.core.models.store import Period, StoreInfo
from app.core.services.business_hours_calculator import BusinessHoursCalculator, DailyBusinessHours
from app.core.services.transfer_service import TransferService


class TestTransferService:
    """TransferServiceのテストクラス"""

    @pytest.fixture
    def settings(self):
        """テスト用設定"""
        return Settings(
            livekit_url="ws://localhost:7880",
            livekit_api_key="test-key",
            livekit_api_secret="test-secret",
            dynamodb_table_name="test-table",
            deepgram_api_key="test-key",
            google_application_credentials="/path/to/test-credentials.json",
        )

    @pytest.fixture
    def business_hours_calculator_open(self):
        """営業時間内を返すBusinessHoursCalculatorのモック"""
        calculator = MagicMock(spec=BusinessHoursCalculator)

        # 営業時間内のDailyBusinessHoursを返すように設定（24時間営業）
        business_hours = DailyBusinessHours(
            day_of_week=DayOfWeek.MONDAY, periods=[Period(start_time="00:00", end_time="23:59")]
        )
        calculator.calculate_business_hours.return_value = business_hours

        return calculator

    @pytest.fixture
    def business_hours_calculator_closed(self):
        """営業時間外を返すBusinessHoursCalculatorのモック"""
        calculator = MagicMock(spec=BusinessHoursCalculator)

        # 休業日（None）を返すように設定
        calculator.calculate_business_hours.return_value = None

        return calculator

    @pytest.fixture
    def store_info(self):
        """店舗情報"""
        return StoreInfo(
            name="テスト店舗",
            phone_number="+810000000001",  # DynamoDBから取得する転送先電話番号
            cooking_time_minutes=15,
            system_time_minutes=10,
            takeout_start_days_offset=0,
            takeout_end_days_offset=7,
            delivery_store_id="test-delivery-001",
        )

    def test_can_transfer_now_営業時間内(self, settings, store_info, business_hours_calculator_open):
        """営業時間内の転送可否判定"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        # menusとtemporary_hoursを明示的に渡す
        can_transfer, reason = service.can_transfer_now(menus=[], temporary_hours=[])

        assert can_transfer is True
        assert reason == ""

    def test_can_transfer_now_営業時間外(self, settings, store_info, business_hours_calculator_closed):
        """営業時間外の転送可否判定"""
        service = TransferService(settings, store_info, business_hours_calculator_closed)

        # menusとtemporary_hoursを明示的に渡す
        can_transfer, reason = service.can_transfer_now(menus=[], temporary_hours=[])

        assert can_transfer is False
        assert reason == "本日は休業日のため、転送できません"

    def test_can_transfer_now_電話番号未設定(self, settings, business_hours_calculator_open):
        """転送先電話番号が未設定の場合"""
        # 店舗情報の電話番号を空に設定
        store_info_no_phone = StoreInfo(
            name="テスト店舗",
            phone_number="",  # 空文字列
            cooking_time_minutes=15,
            system_time_minutes=10,
            takeout_start_days_offset=0,
            takeout_end_days_offset=7,
            delivery_store_id="test-delivery-001",
        )
        service = TransferService(settings, store_info_no_phone, business_hours_calculator_open)

        # menusとtemporary_hoursを明示的に渡す
        can_transfer, reason = service.can_transfer_now(menus=[], temporary_hours=[])

        assert can_transfer is False
        assert reason == "転送先電話番号が設定されていません"

    def test_get_transfer_destination(self, settings, store_info, business_hours_calculator_open):
        """転送先電話番号の取得"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        destination = service.get_transfer_destination()

        assert destination == "tel:+810000000001"

    def test_format_transfer_message(self, settings, store_info, business_hours_calculator_open):
        """転送時のメッセージ生成"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        message = service.format_transfer_message()

        assert message == "それでは店舗にお繋ぎいたします。少々お待ちください。"

    def test_format_transfer_failure_message_営業時間外(self, settings, store_info, business_hours_calculator_open):
        """転送失敗時のメッセージ生成（営業時間外）"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        message = service.format_transfer_failure_message("営業時間外")

        expected = (
            "申し訳ございません。現在は営業時間外のため、お繋ぎすることができません。営業時間内に改めてお電話ください。"
        )
        assert message == expected

    def test_format_transfer_failure_message_臨時休業(self, settings, store_info, business_hours_calculator_open):
        """転送失敗時のメッセージ生成（臨時休業）"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        message = service.format_transfer_failure_message("臨時休業")

        expected = "申し訳ございません。本日は臨時休業のため、お繋ぎすることができません。"
        assert message == expected

    def test_format_transfer_failure_message_その他(self, settings, store_info, business_hours_calculator_open):
        """転送失敗時のメッセージ生成（その他）"""
        service = TransferService(settings, store_info, business_hours_calculator_open)

        message = service.format_transfer_failure_message("技術的な問題")

        expected = (
            "申し訳ございません。技術的な問題により、"
            "お繋ぎすることができません。恐れ入りますが、直接店舗にお電話ください。"
        )
        assert message == expected
