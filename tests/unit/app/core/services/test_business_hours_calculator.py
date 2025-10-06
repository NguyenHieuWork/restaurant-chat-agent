"""BusinessHoursCalculatorのテスト"""

from datetime import date
from unittest.mock import Mock

from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, Period, TemporaryHours
from app.core.services.business_hours_calculator import BusinessHoursCalculator


class TestBusinessHoursCalculator:
    """BusinessHoursCalculatorのテストクラス"""

    def setup_method(self):
        """テストメソッドごとのセットアップ"""
        self.calculator = BusinessHoursCalculator()

    def _create_mock_menu(self, day_periods: dict[DayOfWeek, list[Period]]) -> Menu:
        """テスト用のMenuモックを作成"""
        menu = Mock(spec=Menu)
        menu.day_of_week_periods = day_periods
        return menu

    def _create_mock_period(self, start: str, end: str) -> Period:
        """テスト用のPeriodモックを作成"""
        period = Mock(spec=Period)
        period.start_time = start
        period.end_time = end
        return period

    def _create_mock_temporary_hours(
        self, start_time: str | None, end_time: str | None, is_closed: bool = False
    ) -> TemporaryHours:
        """テスト用のTemporaryHoursモックを作成"""
        temp_hours = Mock(spec=TemporaryHours)
        temp_hours.start_time = start_time
        temp_hours.end_time = end_time
        temp_hours.is_closed = is_closed
        return temp_hours

    def test_通常の営業時間計算_単一メニュー(self):
        """単一メニューからの営業時間計算"""
        # 月曜日のメニュー
        monday_periods = [self._create_mock_period("11:00", "14:00"), self._create_mock_period("17:00", "21:00")]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: monday_periods})

        # 2024年1月8日は月曜日
        target_date = date(2024, 1, 8)

        result = self.calculator.calculate_business_hours([menu], [], target_date)

        assert result is not None
        assert result.day_of_week == DayOfWeek.MONDAY
        assert len(result.periods) == 2
        assert result.periods[0].start_time == "11:00"
        assert result.periods[0].end_time == "14:00"
        assert result.periods[1].start_time == "17:00"
        assert result.periods[1].end_time == "21:00"

    def test_複数メニューの営業時間統合(self):
        """複数メニューから営業時間を統合"""
        # メニュー1: 11:00-14:00
        menu1_periods = [self._create_mock_period("11:00", "14:00")]
        menu1 = self._create_mock_menu({DayOfWeek.MONDAY: menu1_periods})

        # メニュー2: 17:00-21:00
        menu2_periods = [self._create_mock_period("17:00", "21:00")]
        menu2 = self._create_mock_menu({DayOfWeek.MONDAY: menu2_periods})

        target_date = date(2024, 1, 8)  # 月曜日

        result = self.calculator.calculate_business_hours([menu1, menu2], [], target_date)

        assert result is not None
        assert len(result.periods) == 2
        # 時間順にソートされていることを確認
        assert result.periods[0].start_time == "11:00"
        assert result.periods[1].start_time == "17:00"

    def test_重複する営業時間の統合(self):
        """重複する時間帯を統合"""
        # メニュー1: 11:00-15:00
        menu1_periods = [self._create_mock_period("11:00", "15:00")]
        menu1 = self._create_mock_menu({DayOfWeek.MONDAY: menu1_periods})

        # メニュー2: 14:00-18:00（一部重複）
        menu2_periods = [self._create_mock_period("14:00", "18:00")]
        menu2 = self._create_mock_menu({DayOfWeek.MONDAY: menu2_periods})

        target_date = date(2024, 1, 8)  # 月曜日

        result = self.calculator.calculate_business_hours([menu1, menu2], [], target_date)

        assert result is not None
        assert len(result.periods) == 1
        # 11:00-18:00に統合される
        assert result.periods[0].start_time == "11:00"
        assert result.periods[0].end_time == "18:00"

    def test_メニューがない曜日(self):
        """対象曜日のメニューがない場合"""
        # 月曜日のメニューのみ
        monday_periods = [self._create_mock_period("11:00", "14:00")]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: monday_periods})

        # 火曜日を指定
        target_date = date(2024, 1, 9)  # 火曜日

        result = self.calculator.calculate_business_hours([menu], [], target_date)

        assert result is None

    def test_臨時休業日(self):
        """臨時休業日の処理"""
        # 通常のメニュー
        monday_periods = [self._create_mock_period("11:00", "21:00")]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: monday_periods})

        # 臨時休業
        temp_hours = self._create_mock_temporary_hours(
            start_time="2024-01-08T00:00:00", end_time="2024-01-08T23:59:00", is_closed=True
        )

        target_date = date(2024, 1, 8)  # 月曜日

        result = self.calculator.calculate_business_hours([menu], [temp_hours], target_date)

        assert result is None

    def test_臨時営業時間が優先(self):
        """臨時営業時間が通常営業時間より優先される"""
        # 通常のメニュー: 11:00-21:00
        monday_periods = [self._create_mock_period("11:00", "21:00")]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: monday_periods})

        # 臨時営業時間: 10:00-22:00
        temp_hours = self._create_mock_temporary_hours(
            start_time="2024-01-08T10:00:00", end_time="2024-01-08T22:00:00", is_closed=False
        )

        target_date = date(2024, 1, 8)  # 月曜日

        result = self.calculator.calculate_business_hours([menu], [temp_hours], target_date)

        assert result is not None
        assert len(result.periods) == 1
        assert result.periods[0].start_time == "10:00"
        assert result.periods[0].end_time == "22:00"

    def test_日付を跨ぐ営業時間(self):
        """日付を跨ぐ営業時間の処理"""
        # 20:00-翌2:00の営業
        monday_periods = [self._create_mock_period("20:00", "26:00")]  # 26:00 = 翌2:00
        menu = self._create_mock_menu({DayOfWeek.MONDAY: monday_periods})

        target_date = date(2024, 1, 8)  # 月曜日

        result = self.calculator.calculate_business_hours([menu], [], target_date)

        assert result is not None
        assert len(result.periods) == 1
        assert result.periods[0].start_time == "20:00"
        assert result.periods[0].end_time == "26:00"

    def test_複数の臨時営業時間_最初の一致が使用される(self):
        """複数の臨時営業時間がある場合、最初に一致したものが使用される"""
        menu_periods = [self._create_mock_period("11:00", "21:00")]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: menu_periods})

        # 複数の臨時営業時間（同じ日）
        temp_hours1 = self._create_mock_temporary_hours(
            start_time="2024-01-08T10:00:00", end_time="2024-01-08T15:00:00", is_closed=False
        )
        temp_hours2 = self._create_mock_temporary_hours(
            start_time="2024-01-08T17:00:00", end_time="2024-01-08T22:00:00", is_closed=False
        )

        target_date = date(2024, 1, 8)

        result = self.calculator.calculate_business_hours([menu], [temp_hours1, temp_hours2], target_date)

        assert result is not None
        assert len(result.periods) == 1
        # 最初の臨時営業時間が使用される
        assert result.periods[0].start_time == "10:00"
        assert result.periods[0].end_time == "15:00"

    def test_空のメニューリスト(self):
        """メニューが空の場合"""
        result = self.calculator.calculate_business_hours([], [], date(2024, 1, 8))
        assert result is None

    def test_連続しない複数の営業時間帯(self):
        """連続しない複数の時間帯がソートされて返される"""
        periods = [
            self._create_mock_period("17:00", "21:00"),  # 夕方
            self._create_mock_period("11:00", "14:00"),  # 昼
            self._create_mock_period("07:00", "09:00"),  # 朝
        ]
        menu = self._create_mock_menu({DayOfWeek.MONDAY: periods})

        target_date = date(2024, 1, 8)

        result = self.calculator.calculate_business_hours([menu], [], target_date)

        assert result is not None
        assert len(result.periods) == 3
        # 時間順にソートされている
        assert result.periods[0].start_time == "07:00"
        assert result.periods[1].start_time == "11:00"
        assert result.periods[2].start_time == "17:00"
