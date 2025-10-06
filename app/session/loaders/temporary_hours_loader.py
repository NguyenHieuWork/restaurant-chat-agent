"""臨時営業時間データのローダー"""

import json
from pathlib import Path
from typing import Any

from app.core.models.store import TemporaryHours


class TemporaryHoursLoader:
    """臨時営業時間データのローダー"""

    def __init__(self):
        self.json_path = Path(__file__).parent.parent.parent.parent / "demo_data" / "temporary_hours.json"

    def transform_data(self, raw_data: dict[str, Any]) -> dict[str, Any]:
        """JSONデータからTemporaryHoursデータを生成"""
        start_time = raw_data.get("start_time", "")
        end_time = raw_data.get("end_time", "")

        # YYYYMMDDHHMM形式をISO形式に変換
        if len(start_time) == 12 and start_time.isdigit():
            start_time = (
                f"{start_time[:4]}-{start_time[4:6]}-{start_time[6:8]}T{start_time[8:10]}:{start_time[10:12]}:00"
            )
        if len(end_time) == 12 and end_time.isdigit():
            end_time = f"{end_time[:4]}-{end_time[4:6]}-{end_time[6:8]}T{end_time[8:10]}:{end_time[10:12]}:00"

        return {
            "id": raw_data.get("_id", ""),
            "start_time": start_time,
            "end_time": end_time,
            "is_closed": raw_data.get("is_closed", False),
        }

    def load_by_delivery_store_id(self, delivery_store_id: str) -> list[TemporaryHours]:
        """指定された店舗IDの臨時営業時間を取得"""
        try:
            with open(self.json_path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            # 臨時営業時間はオプションなので、ファイルがなければ空リストを返す
            return []
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON in temporary hours data file: {e}")

        if not isinstance(data, list):
            raise RuntimeError(f"Temporary hours data must be a list, got {type(data).__name__}")

        results = []
        for item in data:
            if isinstance(item, dict) and delivery_store_id in item.get("delivery_store_ids", []):
                try:
                    transformed = self.transform_data(item)
                    results.append(TemporaryHours(**transformed))  # type: ignore[misc]
                except Exception as e:
                    raise RuntimeError(f"Failed to transform temporary hours data: {e}")

        return results
