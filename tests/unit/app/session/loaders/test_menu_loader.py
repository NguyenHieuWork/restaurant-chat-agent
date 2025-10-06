"""MenuLoaderのテスト"""

import json
import tempfile
from pathlib import Path

import pytest

from app.session.loaders.menu_loader import MenuLoader


class TestMenuLoader:
    """MenuLoaderのテストクラス"""

    @pytest.fixture
    def menu_data(self):
        """テスト用メニューデータ"""
        return [
            {
                "_id": "menu1",
                "delivery_store_id": "store1",
                "title": {"translation": {"ja": "ランチメニュー"}},
                "day_of_week_periods": [
                    {
                        "day_of_week": "MONDAY",
                        "periods": [
                            {"start_time": "1100", "end_time": "1400"},
                            {"start_time": "1700", "end_time": "2100"},
                        ],
                    },
                    {
                        "day_of_week": "TUESDAY",
                        "periods": [{"start_time": "1100", "end_time": "1400"}],
                    },
                ],
            },
            {
                "_id": "menu2",
                "delivery_store_id": "store2",
                "title": {"translation": {"ja": "ディナーメニュー"}},
                "day_of_week_periods": [
                    {
                        "day_of_week": "MONDAY",
                        "periods": [{"start_time": "1700", "end_time": "2200"}],
                    }
                ],
            },
        ]

    @pytest.fixture
    def temp_json_file(self, menu_data):
        """一時的なJSONファイル"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(menu_data, f, ensure_ascii=False)
            temp_path = Path(f.name)
        yield temp_path
        temp_path.unlink()

    def test_load_by_delivery_store_id_success(self, temp_json_file):
        """メニュー読み込み - 成功"""
        loader = MenuLoader()
        loader.json_path = temp_json_file

        menus = loader.load_by_delivery_store_id("store1")
        assert len(menus) == 1
        assert menus[0].id == "menu1"
        assert menus[0].name == "ランチメニュー"
        assert len(menus[0].day_of_week_periods) == 2

    def test_load_by_delivery_store_id_not_found(self, temp_json_file):
        """メニュー読み込み - 店舗ID不一致"""
        loader = MenuLoader()
        loader.json_path = temp_json_file

        menus = loader.load_by_delivery_store_id("store999")
        assert len(menus) == 0

    def test_load_by_delivery_store_id_file_not_found(self):
        """メニュー読み込み - ファイルなし"""
        loader = MenuLoader()
        loader.json_path = Path("/nonexistent/path.json")

        with pytest.raises(RuntimeError) as exc_info:
            loader.load_by_delivery_store_id("store1")
        assert "Menu data file not found" in str(exc_info.value)

    def test_load_by_delivery_store_id_invalid_json(self):
        """メニュー読み込み - 無効なJSON"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            f.write("{ invalid json")
            temp_path = Path(f.name)

        try:
            loader = MenuLoader()
            loader.json_path = temp_path

            with pytest.raises(RuntimeError) as exc_info:
                loader.load_by_delivery_store_id("store1")
            assert "Invalid JSON in menu data file" in str(exc_info.value)
        finally:
            temp_path.unlink()

    def test_load_by_delivery_store_id_not_list(self):
        """メニュー読み込み - リストでないデータ"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"not": "a list"}, f)
            temp_path = Path(f.name)

        try:
            loader = MenuLoader()
            loader.json_path = temp_path

            with pytest.raises(RuntimeError) as exc_info:
                loader.load_by_delivery_store_id("store1")
            assert "Menu data must be a list" in str(exc_info.value)
        finally:
            temp_path.unlink()

    def test_transform_data_success(self):
        """データ変換 - 成功"""
        loader = MenuLoader()
        raw_data = {
            "_id": "menu1",
            "title": {"translation": {"ja": "テストメニュー"}},
            "day_of_week_periods": [
                {
                    "day_of_week": "MONDAY",
                    "periods": [{"start_time": "1100", "end_time": "1400"}],
                }
            ],
        }

        result = loader.transform_data(raw_data)
        assert result["id"] == "menu1"
        assert result["name"] == "テストメニュー"
        assert len(result["day_of_week_periods"]) == 1

    def test_transform_data_invalid_day_of_week(self):
        """データ変換 - 無効な曜日"""
        loader = MenuLoader()
        raw_data = {
            "_id": "menu1",
            "title": {"translation": {"ja": "テストメニュー"}},
            "day_of_week_periods": [
                {
                    "day_of_week": "INVALID_DAY",
                    "periods": [{"start_time": "1100", "end_time": "1400"}],
                }
            ],
        }

        result = loader.transform_data(raw_data)
        assert len(result["day_of_week_periods"]) == 0  # 無効な曜日はスキップされる

    def test_format_time_from_json_valid_cases(self):
        """時刻フォーマット変換 - 有効なケース"""
        loader = MenuLoader()

        test_cases = [
            ("0000", "00:00"),  # 真夜中
            ("1030", "10:30"),  # 一般的な時刻
            ("2359", "23:59"),  # 一日の終わり
        ]

        for input_time, expected in test_cases:
            result = loader._format_time_from_json(input_time)
            assert result == expected

    def test_format_time_from_json_invalid_cases(self):
        """時刻フォーマット変換 - 無効なケース"""
        loader = MenuLoader()

        test_cases = [
            "12:30",  # 既にフォーマット済み
            "123",  # 3桁
            "12345",  # 5桁
            "ab12",  # 数字以外
        ]

        for input_time in test_cases:
            result = loader._format_time_from_json(input_time)
            assert result == input_time  # そのまま返される
