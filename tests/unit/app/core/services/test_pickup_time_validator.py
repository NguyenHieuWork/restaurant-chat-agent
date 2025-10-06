"""PickupTimeValidatorのテスト"""

from datetime import datetime

import pytest

from app.core.models.enums import DayOfWeek
from app.core.models.pickup_time import PickupTimeInterpretation
from app.core.models.store import Menu, Period, StoreInfo, TemporaryHours
from app.core.models.validation import PickupTimeErrorKind
from app.core.services.pickup_time_validator import PickupTimeValidator


class MockDateTime:
    """datetimeのモッククラス"""

    def __init__(self, fixed_datetime):
        self.fixed = fixed_datetime

    def now(self, tz=None):
        """常に固定された日時を返す"""
        return self.fixed

    def strptime(self, date_string, format_string):
        """通常のstrptimeを呼び出す"""
        return datetime.strptime(date_string, format_string)

    def combine(self, date, time):
        """通常のcombineを呼び出す"""
        return datetime.combine(date, time)


@pytest.fixture
def store_info():
    """テスト用の店舗情報"""
    return StoreInfo(
        name="テスト店舗",
        phone_number="03-1234-5678",
        cooking_time_minutes=15,
        system_time_minutes=10,
        takeout_start_days_offset=0,
        takeout_end_days_offset=7,
    )


@pytest.fixture
def sample_menu():
    """テスト用のメニュー（月〜金: 11:00-14:00, 17:00-21:00）"""
    periods = [
        Period(start_time="11:00", end_time="14:00"),
        Period(start_time="17:00", end_time="21:00"),
    ]

    return Menu(
        id="menu1",
        name="通常メニュー",
        day_of_week_periods={
            DayOfWeek.MONDAY: periods,
            DayOfWeek.TUESDAY: periods,
            DayOfWeek.WEDNESDAY: periods,
            DayOfWeek.THURSDAY: periods,
            DayOfWeek.FRIDAY: periods,
        },
    )


class TestPickupTimeValidator:
    """PickupTimeValidatorのテストクラス"""

    def test_validate_valid_pickup_time(self, store_info, sample_menu, monkeypatch):
        """正常な受取時間の検証"""
        # 月曜日の12:00を想定
        monday = datetime(2024, 1, 22, 10, 0)  # 2024年1月22日は月曜日

        # datetimeモジュール全体をモック
        class MockDateTime:
            @staticmethod
            def now():
                return monday

            @staticmethod
            def strptime(date_string, format_string):
                return datetime.strptime(date_string, format_string)

            @staticmethod
            def combine(date, time):
                return datetime.combine(date, time)

            @staticmethod
            def fromisoformat(date_string):
                return datetime.fromisoformat(date_string)

        monkeypatch.setattr("app.core.services.pickup_time_validator.datetime", MockDateTime)

        validator = PickupTimeValidator(store_info, [sample_menu])
        interpretation = PickupTimeInterpretation(
            date="2024-01-22",
            time="12:00",
            needs_clarification=False,
            interpretation_type="absolute",
        )

        result = validator.validate_from_interpretation(interpretation)

        # エラーの詳細を出力
        if not result.valid:
            print(f"Validation failed: {result.message}")
            print(f"Error kind: {result.error_kind}")

        assert result.valid is True
        assert result.data["display_date"] == "01月22日"
        assert result.data["display_time"] == "午後12時00分"

    def test_validate_past_time(self, store_info, sample_menu):
        """過去時間の検証"""
        now = datetime(2024, 1, 22, 15, 0)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(
                "app.core.services.pickup_time_validator.datetime",
                MockDateTime(now),
            )

            validator = PickupTimeValidator(store_info, [sample_menu])
            interpretation = PickupTimeInterpretation(
                date="2024-01-22",
                time="12:00",  # 過去の時間
                needs_clarification=False,
                interpretation_type="absolute",
            )

            result = validator.validate_from_interpretation(interpretation)

            assert result.valid is False
            assert result.error_kind == PickupTimeErrorKind.ERR_TARGET_DATE_BEFORE_CURRENT_TIME
            assert "過去の時間" in result.message

    def test_validate_outside_business_hours(self, store_info, sample_menu):
        """営業時間外の検証"""
        monday = datetime(2024, 1, 22, 10, 0)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(
                "app.core.services.pickup_time_validator.datetime",
                MockDateTime(monday),
            )

            validator = PickupTimeValidator(store_info, [sample_menu])
            interpretation = PickupTimeInterpretation(
                date="2024-01-22",
                time="15:00",  # 14:00-17:00は営業時間外
                needs_clarification=False,
                interpretation_type="absolute",
            )

            result = validator.validate_from_interpretation(interpretation)

            assert result.valid is False
            assert result.error_kind == PickupTimeErrorKind.ERR_STORE_MENU_NOT_AVAILABLE
            assert "11:00-14:00, 17:00-21:00" in result.message

    def test_validate_cooking_time_insufficient(self, store_info, sample_menu):
        """調理時間不足の検証"""
        # 現在時刻: 10:45, 最短受取時間: 11:20（調理15分+システム10分+10分単位切り上げ）
        now = datetime(2024, 1, 22, 10, 45)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(
                "app.core.services.pickup_time_validator.datetime",
                MockDateTime(now),
            )

            validator = PickupTimeValidator(store_info, [sample_menu])
            interpretation = PickupTimeInterpretation(
                date="2024-01-22",
                time="11:00",  # 調理時間が不足
                needs_clarification=False,
                interpretation_type="absolute",
            )

            result = validator.validate_from_interpretation(interpretation)

            assert result.valid is False
            assert result.error_kind == PickupTimeErrorKind.ERR_COOKING_TIME_NOT_AVAILABLE
            assert "11:10以降" in result.message

    def test_validate_temporary_closed(self, store_info, sample_menu):
        """臨時休業日の検証"""
        monday = datetime(2024, 1, 22, 10, 0)
        temporary_hours = [
            TemporaryHours(
                id="temp1",
                is_closed=True,
                start_time="2024-01-22T00:00:00",
                end_time="2024-01-22T23:59:59",
            )
        ]

        with pytest.MonkeyPatch.context() as m:
            m.setattr(
                "app.core.services.pickup_time_validator.datetime",
                MockDateTime(monday),
            )

            validator = PickupTimeValidator(store_info, [sample_menu], temporary_hours)
            interpretation = PickupTimeInterpretation(
                date="2024-01-22",
                time="12:00",
                needs_clarification=False,
                interpretation_type="absolute",
            )

            result = validator.validate_from_interpretation(interpretation)

            assert result.valid is False
            assert result.error_kind == PickupTimeErrorKind.ERR_TEMPORARY_CLOSED
            assert "臨時休業日" in result.message

    def test_validate_suggestion_request(self, store_info, sample_menu):
        """最短時間提案要求の処理"""
        # 現在時刻: 10:30, 最短受取時間: 11:00（切り上げ後、営業開始時刻）
        now = datetime(2024, 1, 22, 10, 30)
        with pytest.MonkeyPatch.context() as m:
            m.setattr(
                "app.core.services.pickup_time_validator.datetime",
                MockDateTime(now),
            )

            validator = PickupTimeValidator(store_info, [sample_menu])
            interpretation = PickupTimeInterpretation(
                date="",
                time="",
                needs_clarification=False,
                interpretation_type="suggestion_request",
            )

            result = validator.validate_from_interpretation(interpretation)

            assert result.valid is True
            assert result.data["display_time"] == "午前11時00分"

    def test_validate_needs_clarification(self, store_info, sample_menu):
        """曖昧な時間で確認が必要な場合"""
        validator = PickupTimeValidator(store_info, [sample_menu])
        interpretation = PickupTimeInterpretation(
            date="",
            time="",
            needs_clarification=True,
            interpretation_type="absolute",
            clarification_message="お昼頃とは何時頃をご希望でしょうか？",
        )

        result = validator.validate_from_interpretation(interpretation)

        assert result.valid is False
        assert result.error_kind == PickupTimeErrorKind.ERR_INVALID_DATETIME
        assert result.message == "お昼頃とは何時頃をご希望でしょうか？"

    def test_format_time_with_ampm(self, store_info):
        """時刻の午前/午後フォーマット"""
        validator = PickupTimeValidator(store_info)

        # 午前のテスト
        assert validator._format_time_with_ampm(datetime(2024, 1, 1, 9, 30)) == "午前9時30分"
        assert validator._format_time_with_ampm(datetime(2024, 1, 1, 0, 0)) == "午前12時00分"

        # 午後のテスト
        assert validator._format_time_with_ampm(datetime(2024, 1, 1, 12, 0)) == "午後12時00分"
        assert validator._format_time_with_ampm(datetime(2024, 1, 1, 15, 30)) == "午後3時30分"
        assert validator._format_time_with_ampm(datetime(2024, 1, 1, 21, 0)) == "午後9時00分"
