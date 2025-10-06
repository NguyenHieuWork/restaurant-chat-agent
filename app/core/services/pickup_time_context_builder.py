"""LLM用の受取時間コンテキスト生成モジュール"""

from datetime import date, datetime, timedelta
from typing import Any

from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, StoreInfo, TemporaryHours
from app.core.services.business_hours_calculator import BusinessHoursCalculator


class PickupTimeContextBuilder:
    """LLM用の受取時間コンテキストを生成するクラス"""

    def __init__(self):
        self.business_hours_calculator = BusinessHoursCalculator()

    def build_context(
        self,
        store_info: StoreInfo,
        menus: list[Menu],
        temporary_hours: list[TemporaryHours],
        current_datetime: datetime | None = None,
    ) -> dict[str, Any]:
        """
        LLM用の受取時間コンテキストを生成

        Args:
            store_info: 店舗情報
            menus: メニューリスト
            temporary_hours: 臨時営業時間リスト
            current_datetime: 現在日時（テスト用）

        Returns:
            LLM用コンテキスト辞書
        """
        if current_datetime is None:
            current_datetime = datetime.now()

        # 最短受取時間の計算
        earliest_pickup = self._calculate_earliest_pickup(store_info, current_datetime)

        # 受取可能期間の計算
        pickup_start = current_datetime.date() + timedelta(days=store_info.takeout_start_days_offset)
        pickup_end = current_datetime.date() + timedelta(days=store_info.takeout_end_days_offset)

        # 営業時間情報の生成（最大7日分）
        store_hours = self._generate_store_hours(menus, temporary_hours, current_datetime.date(), pickup_end)

        # 通常営業時間の生成
        regular_hours = self._generate_regular_hours(menus)

        return {
            "current_datetime": current_datetime.strftime("%Y-%m-%d %H:%M"),
            "store_hours": store_hours,
            "regular_hours": regular_hours,
            "cooking_time": store_info.cooking_time_minutes,
            "earliest_pickup": earliest_pickup.strftime("%Y-%m-%d %H:%M"),
            "pickup_available_period": {
                "start": pickup_start.strftime("%Y-%m-%d"),
                "end": pickup_end.strftime("%Y-%m-%d"),
            },
        }

    def _calculate_earliest_pickup(self, store_info: StoreInfo, current_datetime: datetime) -> datetime:
        """最短受取時間を計算"""
        # 基準時間 = 現在時刻 + 調理時間 + システム時間
        base_time = current_datetime + timedelta(
            minutes=store_info.cooking_time_minutes + store_info.system_time_minutes
        )

        # 10分単位に切り上げ
        minutes = base_time.minute
        rounded_minutes = ((minutes + 9) // 10) * 10

        if rounded_minutes == 60:
            earliest = base_time.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        else:
            earliest = base_time.replace(minute=rounded_minutes, second=0, microsecond=0)

        return earliest

    def _generate_store_hours(
        self, menus: list[Menu], temporary_hours: list[TemporaryHours], start_date: date, end_date: date
    ) -> list[dict[str, Any]]:
        """営業時間情報を生成（最大7日分）"""
        store_hours = []
        current_date = start_date
        days_count = 0

        while current_date <= end_date and days_count < 7:
            daily_hours = self.business_hours_calculator.calculate_business_hours(menus, temporary_hours, current_date)

            if daily_hours is None:
                # 休業日
                store_hours.append(
                    {
                        "date": current_date.strftime("%Y-%m-%d"),
                        "day_of_week": self._get_weekday_name(current_date),
                        "hours": None,
                        "is_closed": True,
                    }
                )
            else:
                # 営業日
                hours_str = ", ".join([f"{period.start_time}-{period.end_time}" for period in daily_hours.periods])
                store_hours.append(
                    {
                        "date": current_date.strftime("%Y-%m-%d"),
                        "day_of_week": self._get_weekday_name(current_date),
                        "hours": hours_str,
                        "is_closed": False,
                    }
                )

            current_date += timedelta(days=1)
            days_count += 1

        return store_hours

    def _generate_regular_hours(self, menus: list[Menu]) -> dict[str, str]:
        """通常営業時間を生成"""
        regular_hours = {}
        weekday_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

        for i, day in enumerate(DayOfWeek):
            # 全メニューから該当曜日の提供時間を収集
            all_periods = []
            for menu in menus:
                if day in menu.day_of_week_periods:
                    all_periods.extend(menu.day_of_week_periods[day])

            if all_periods:
                # 時間帯を統合
                merged_periods = self.business_hours_calculator._merge_periods(all_periods)
                hours_str = ", ".join([f"{period.start_time}-{period.end_time}" for period in merged_periods])
                regular_hours[weekday_names[i]] = hours_str
            else:
                regular_hours[weekday_names[i]] = "休業"

        return regular_hours

    def _get_weekday_name(self, target_date: date) -> str:
        """日付から曜日名を取得"""
        weekday_names = ["月", "火", "水", "木", "金", "土", "日"]
        return weekday_names[target_date.weekday()]
