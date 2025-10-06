"""TemporaryHoursLoaderのテスト"""

import json
import tempfile
from pathlib import Path

import pytest

from app.session.loaders.temporary_hours_loader import TemporaryHoursLoader


class TestTemporaryHoursLoader:
    """TemporaryHoursLoaderのテストクラス"""

    @pytest.fixture
    def temp_hours_data(self):
        """テスト用臨時営業時間データ"""
        return [
            {
                "_id": "temp1",
                "delivery_store_ids": ["store1", "store2"],
                "start_time": "202401011000",
                "end_time": "202401011500",
                "is_closed": False,
            },
            {
                "_id": "temp2",
                "delivery_store_ids": ["store3"],
                "start_time": "202401020000",
                "end_time": "202401022359",
                "is_closed": True,
            },
        ]

    @pytest.fixture
    def temp_json_file(self, temp_hours_data):
        """一時的なJSONファイル"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(temp_hours_data, f, ensure_ascii=False)
            temp_path = Path(f.name)
        yield temp_path
        temp_path.unlink()

    def test_load_by_delivery_store_id_success(self, temp_json_file):
        """臨時営業時間読み込み - 成功"""
        loader = TemporaryHoursLoader()
        loader.json_path = temp_json_file

        hours = loader.load_by_delivery_store_id("store1")
        assert len(hours) == 1
        assert hours[0].id == "temp1"
        assert hours[0].start_time == "2024-01-01T10:00:00"
        assert hours[0].end_time == "2024-01-01T15:00:00"
        assert hours[0].is_closed is False

    def test_load_by_delivery_store_id_file_not_found(self):
        """臨時営業時間読み込み - ファイルなし（空リストを返す）"""
        loader = TemporaryHoursLoader()
        loader.json_path = Path("/nonexistent/path.json")

        hours = loader.load_by_delivery_store_id("store1")
        assert hours == []

    def test_transform_data_yyyymmddhhmm_format(self):
        """データ変換 - YYYYMMDDHHMM形式"""
        loader = TemporaryHoursLoader()
        raw_data = {
            "_id": "temp1",
            "start_time": "202401011030",
            "end_time": "202401011530",
            "is_closed": False,
        }

        result = loader.transform_data(raw_data)
        assert result["start_time"] == "2024-01-01T10:30:00"
        assert result["end_time"] == "2024-01-01T15:30:00"

    def test_transform_data_iso_format(self):
        """データ変換 - 既にISO形式"""
        loader = TemporaryHoursLoader()
        raw_data = {
            "_id": "temp1",
            "start_time": "2024-01-01T10:30:00",
            "end_time": "2024-01-01T15:30:00",
            "is_closed": False,
        }

        result = loader.transform_data(raw_data)
        assert result["start_time"] == "2024-01-01T10:30:00"
        assert result["end_time"] == "2024-01-01T15:30:00"

    def test_transform_data_invalid_format(self):
        """データ変換 - 無効な形式"""
        loader = TemporaryHoursLoader()
        raw_data = {
            "_id": "temp1",
            "start_time": "invalid",
            "end_time": "202401011530",
            "is_closed": False,
        }

        result = loader.transform_data(raw_data)
        assert result["start_time"] == "invalid"  # そのまま返される
        assert result["end_time"] == "2024-01-01T15:30:00"
