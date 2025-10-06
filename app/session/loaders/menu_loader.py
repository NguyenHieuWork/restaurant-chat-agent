"""メニューデータのローダー"""

import json
from pathlib import Path
from typing import Any

from app.core.models.enums import DayOfWeek
from app.core.models.store import Menu, Period


class MenuLoader:
    """メニューデータのローダー"""

    def __init__(self):
        self.json_path = Path(__file__).parent.parent.parent.parent / "demo_data" / "menu.json"

    def _format_time_from_json(self, time_str: str) -> str:
        """JSONの時刻フォーマット ("1030") をHH:MM形式に変換"""
        if len(time_str) == 4 and time_str.isdigit():
            return f"{time_str[:2]}:{time_str[2:]}"
        return time_str

    def transform_data(self, raw_data: dict[str, Any]) -> dict[str, Any]:
        """JSONデータからMenuデータを生成"""
        result: dict[str, Any] = {
            "id": raw_data.get("_id", ""),
            "name": raw_data.get("title", {}).get("translation", {}).get("ja", ""),
            "day_of_week_periods": {},
        }

        day_of_week_periods = raw_data.get("day_of_week_periods", [])

        for period_data in day_of_week_periods:
            day_str = period_data.get("day_of_week", "")
            try:
                day_of_week = DayOfWeek[day_str.upper()]
            except KeyError:
                continue

            periods = []
            for period in period_data.get("periods", []):
                if not isinstance(period, dict):
                    continue

                start_time = period.get("start_time")
                end_time = period.get("end_time")

                if start_time and end_time:
                    # 時刻フォーマットの変換
                    start_time = self._format_time_from_json(start_time)
                    end_time = self._format_time_from_json(end_time)

                    periods.append(Period(start_time=start_time, end_time=end_time))

            if periods:  # 空でない場合のみ追加
                result["day_of_week_periods"][day_of_week] = periods

        return result

    def load_by_delivery_store_id(self, delivery_store_id: str) -> list[Menu]:
        """指定された店舗IDのメニューを取得"""
        try:
            with open(self.json_path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            raise RuntimeError(f"Menu data file not found: {self.json_path}")
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON in menu data file: {e}")

        if not isinstance(data, list):
            raise RuntimeError(f"Menu data must be a list, got {type(data).__name__}")

        results = []
        for item in data:
            if isinstance(item, dict) and item.get("delivery_store_id") == delivery_store_id:
                try:
                    transformed = self.transform_data(item)
                    results.append(Menu(**transformed))  # type: ignore[misc]
                except Exception as e:
                    raise RuntimeError(f"Failed to transform menu data: {e}")

        return results
