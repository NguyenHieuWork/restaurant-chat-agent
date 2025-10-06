"""PickupTimeContextBuilderのテスト"""

from datetime import datetime

import pytest

from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, Period, StoreInfo, TemporaryHours
from app.core.services.pickup_time_context_builder import PickupTimeContextBuilder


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
    """テスト用のメニュー"""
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
            DayOfWeek.SATURDAY: [Period(start_time="11:00", end_time="15:00")],
            # 日曜日は休業
        },
    )


class TestPickupTimeContextBuilder:
    """PickupTimeContextBuilderのテストクラス"""

    def test_build_context_basic(self, store_info, sample_menu):
        """基本的なコンテキスト生成"""
        builder = PickupTimeContextBuilder()
        current_datetime = datetime(2024, 1, 22, 10, 30)  # 月曜日

        context = builder.build_context(
            store_info=store_info,
            menus=[sample_menu],
            temporary_hours=[],
            current_datetime=current_datetime,
        )

        assert context["current_datetime"] == "2024-01-22 10:30"
        assert context["cooking_time"] == 15
        assert context["earliest_pickup"] == "2024-01-22 11:00"  # 10:30 + 25分 = 10:55 → 11:00に切り上げ
        assert context["pickup_available_period"]["start"] == "2024-01-22"
        assert context["pickup_available_period"]["end"] == "2024-01-29"

    def test_build_context_store_hours(self, store_info, sample_menu):
        """営業時間情報の生成"""
        builder = PickupTimeContextBuilder()
        current_datetime = datetime(2024, 1, 22, 10, 30)  # 月曜日

        context = builder.build_context(
            store_info=store_info,
            menus=[sample_menu],
            temporary_hours=[],
            current_datetime=current_datetime,
        )

        # 営業時間情報の確認（7日分）
        assert len(context["store_hours"]) == 7

        # 月曜日
        monday = context["store_hours"][0]
        assert monday["date"] == "2024-01-22"
        assert monday["day_of_week"] == "月"
        assert monday["hours"] == "11:00-14:00, 17:00-21:00"
        assert monday["is_closed"] is False

        # 日曜日（休業日）
        sunday = context["store_hours"][6]
        assert sunday["date"] == "2024-01-28"
        assert sunday["day_of_week"] == "日"
        assert sunday["hours"] is None
        assert sunday["is_closed"] is True

    def test_build_context_with_temporary_hours(self, store_info, sample_menu):
        """臨時営業時間がある場合のコンテキスト生成"""
        builder = PickupTimeContextBuilder()
        current_datetime = datetime(2024, 1, 22, 10, 30)

        # 月曜日を臨時休業に設定
        temporary_hours = [
            TemporaryHours(
                id="temp1",
                is_closed=True,
                start_time="2024-01-22T00:00:00",
                end_time="2024-01-22T23:59:59",
            )
        ]

        context = builder.build_context(
            store_info=store_info,
            menus=[sample_menu],
            temporary_hours=temporary_hours,
            current_datetime=current_datetime,
        )

        # 月曜日が休業日になっているか確認
        monday = context["store_hours"][0]
        assert monday["is_closed"] is True
        assert monday["hours"] is None

    def test_calculate_earliest_pickup(self, store_info):
        """最短受取時間の計算"""
        builder = PickupTimeContextBuilder()

        # テストケース1: 10:30 → 11:00
        current = datetime(2024, 1, 22, 10, 30)
        earliest = builder._calculate_earliest_pickup(store_info, current)
        assert earliest == datetime(2024, 1, 22, 11, 0)

        # テストケース2: 10:35 → 11:00
        current = datetime(2024, 1, 22, 10, 35)
        earliest = builder._calculate_earliest_pickup(store_info, current)
        assert earliest == datetime(2024, 1, 22, 11, 0)

        # テストケース3: 23:40 → 翌日00:10
        current = datetime(2024, 1, 22, 23, 40)
        earliest = builder._calculate_earliest_pickup(store_info, current)
        assert earliest == datetime(2024, 1, 23, 0, 10)

    def test_generate_regular_hours(self, store_info, sample_menu):
        """通常営業時間の生成"""
        builder = PickupTimeContextBuilder()
        context = builder.build_context(
            store_info=store_info,
            menus=[sample_menu],
            temporary_hours=[],
        )

        regular_hours = context["regular_hours"]
        assert regular_hours["monday"] == "11:00-14:00, 17:00-21:00"
        assert regular_hours["tuesday"] == "11:00-14:00, 17:00-21:00"
        assert regular_hours["saturday"] == "11:00-15:00"
        assert regular_hours["sunday"] == "休業"

    def test_get_weekday_name(self):
        """曜日名の取得"""
        builder = PickupTimeContextBuilder()

        assert builder._get_weekday_name(datetime(2024, 1, 22).date()) == "月"  # 月曜日
        assert builder._get_weekday_name(datetime(2024, 1, 23).date()) == "火"  # 火曜日
        assert builder._get_weekday_name(datetime(2024, 1, 28).date()) == "日"  # 日曜日
