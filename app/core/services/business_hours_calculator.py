"""営業時間計算モジュール"""

from dataclasses import dataclass
from datetime import date, datetime

from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, Period, TemporaryHours


@dataclass
class DailyBusinessHours:
    """特定の日の営業時間情報"""

    day_of_week: DayOfWeek
    periods: list[Period]


class BusinessHoursCalculator:
    """店舗の営業時間を計算するクラス"""

    def calculate_business_hours(
        self, menus: list[Menu], temporary_hours: list[TemporaryHours], target_date: date
    ) -> DailyBusinessHours | None:
        """
        指定日の営業時間を計算する

        Args:
            menus: メニューリスト
            temporary_hours: 臨時営業時間リスト
            target_date: 対象日

        Returns:
            営業時間情報。休業日またはメニューがない場合はNone
        """
        # 臨時休業日チェック
        for temp_hours in temporary_hours:
            if self._is_same_date(temp_hours, target_date) and temp_hours.is_closed:
                return None

        # 臨時営業時間があるかチェック
        for temp_hours in temporary_hours:
            if self._is_same_date(temp_hours, target_date) and not temp_hours.is_closed:
                return self._create_business_hours_from_temporary(temp_hours, target_date)

        # メニューから営業時間を導出
        return self._derive_from_menus(menus, target_date)

    def _is_same_date(self, temp_hours: TemporaryHours, target_date: date) -> bool:
        """臨時営業時間が対象日と一致するかチェック"""
        if temp_hours.start_time is None:
            return False
        # ISO形式の日時をパース
        temp_date = datetime.fromisoformat(temp_hours.start_time).date()
        return temp_date == target_date

    def _create_business_hours_from_temporary(
        self, temp_hours: TemporaryHours, target_date: date
    ) -> DailyBusinessHours:
        """臨時営業時間からBusinessHoursを作成"""
        start_dt = datetime.fromisoformat(temp_hours.start_time)
        end_dt = datetime.fromisoformat(temp_hours.end_time)

        period = Period(start_time=start_dt.strftime("%H:%M"), end_time=end_dt.strftime("%H:%M"))

        return DailyBusinessHours(day_of_week=self._get_day_of_week(target_date), periods=[period])

    def _derive_from_menus(self, menus: list[Menu], target_date: date) -> DailyBusinessHours | None:
        """メニューの提供時間から営業時間を導出"""
        if not menus:
            return None

        day_of_week = self._get_day_of_week(target_date)
        all_periods = []

        # 全メニューから該当曜日の提供時間を収集
        for menu in menus:
            if day_of_week in menu.day_of_week_periods:
                all_periods.extend(menu.day_of_week_periods[day_of_week])

        if not all_periods:
            return None

        # 時間帯を統合
        merged_periods = self._merge_periods(all_periods)

        return DailyBusinessHours(day_of_week=day_of_week, periods=merged_periods)

    def _get_day_of_week(self, target_date: date) -> DayOfWeek:
        """日付から曜日を取得"""
        # Pythonのweekday: 0=月曜日, 6=日曜日
        weekday = target_date.weekday()
        day_mapping = {
            0: DayOfWeek.MONDAY,
            1: DayOfWeek.TUESDAY,
            2: DayOfWeek.WEDNESDAY,
            3: DayOfWeek.THURSDAY,
            4: DayOfWeek.FRIDAY,
            5: DayOfWeek.SATURDAY,
            6: DayOfWeek.SUNDAY,
        }
        return day_mapping[weekday]

    def _merge_periods(self, periods: list[Period]) -> list[Period]:
        """重なっている時間帯をマージ"""
        if not periods:
            return []

        # 開始時間でソート
        sorted_periods = sorted(periods, key=lambda p: p.start_time)
        merged = [sorted_periods[0]]

        for period in sorted_periods[1:]:
            last_merged = merged[-1]

            # 時間が重なっているか連続している場合
            if period.start_time <= last_merged.end_time:
                # 終了時間を更新
                if period.end_time > last_merged.end_time:
                    last_merged.end_time = period.end_time
            else:
                # 重ならない場合は新しい時間帯として追加
                merged.append(period)

        return merged
