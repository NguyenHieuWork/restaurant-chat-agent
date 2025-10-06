"""MenuItemLoaderのユニットテスト"""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from app.session.loaders.menu_item_loader import MenuItemLoader


class TestMenuItemLoader:
    """MenuItemLoaderのテストクラス"""

    @pytest.fixture
    def temp_data_dir(self):
        """一時的なデモデータディレクトリを作成"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def sample_items_data(self):
        """サンプル商品データ"""
        return [
            {
                "_id": "item-001",
                "delivery_store_id": "store-001",
                "can_serve_alone": True,
                "order_method": "TAKE_OUT",
                "sales_state": "AVAILABLE",
                "title": {"translation": {"ja": "ハンバーガー", "ja_kana": "ハンバーガー"}},
                "takeout": {"price": 500, "tax_rate": 8},
                "delivery_store_option_group_sort_objects": [{"id": "group-001", "sort_index": 0}],
                "sales_period_type": "NONE",
            },
            {
                "_id": "item-002",
                "delivery_store_id": "store-001",
                "can_serve_alone": False,  # 単品提供不可
                "order_method": "TAKE_OUT",
                "title": {"translation": {"ja": "チーズ", "ja_kana": "チーズ"}},
                "takeout": {"price": 100, "tax_rate": 8},
            },
            {
                "_id": "item-003",
                "delivery_store_id": "store-002",  # 異なる店舗
                "can_serve_alone": True,
                "order_method": "TAKE_OUT",
                "title": {"translation": {"ja": "ピザ", "ja_kana": "ピザ"}},
                "takeout": {"price": 1000, "tax_rate": 8},
            },
        ]

    @pytest.fixture
    def sample_option_groups_data(self):
        """サンプルオプショングループデータ"""
        return [
            {
                "_id": "group-001",
                "title": {"translation": {"ja": "トッピング"}},
                "quantity": {"min": 0, "max": 3, "max_same_option": 2},
                "delivery_store_item_sort_objects": [{"id": "item-002", "sort_index": 0}],
            }
        ]

    @pytest.fixture
    def loader_with_temp_data(self, temp_data_dir, sample_items_data, sample_option_groups_data):
        """一時データを使用するローダー"""
        # 一時ファイルにデータを書き込む
        items_path = temp_data_dir / "items.json"
        option_groups_path = temp_data_dir / "option_groups.json"

        with open(items_path, "w", encoding="utf-8") as f:
            json.dump(sample_items_data, f)

        with open(option_groups_path, "w", encoding="utf-8") as f:
            json.dump(sample_option_groups_data, f)

        # パスをモックしてローダーを作成
        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = items_path
            loader.option_groups_json_path = option_groups_path
            loader._items_cache = {}
            loader._option_groups_cache = {}
            loader._load_cache()

        return loader

    def test_load_cache_success(self, loader_with_temp_data):
        """キャッシュの読み込みが成功する"""
        assert len(loader_with_temp_data._items_cache) == 3
        assert len(loader_with_temp_data._option_groups_cache) == 1

        # 正しくキャッシュされているか確認
        assert "item-001" in loader_with_temp_data._items_cache
        assert "group-001" in loader_with_temp_data._option_groups_cache

    def test_load_cache_file_not_found(self, temp_data_dir):
        """ファイルが見つからない場合のエラー"""
        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = temp_data_dir / "nonexistent.json"
            loader.option_groups_json_path = temp_data_dir / "option_groups.json"
            loader._items_cache = {}
            loader._option_groups_cache = {}

            with pytest.raises(RuntimeError, match="Items data file not found"):
                loader._load_cache()

    def test_load_cache_invalid_json(self, temp_data_dir):
        """無効なJSONの場合のエラー"""
        items_path = temp_data_dir / "items.json"
        with open(items_path, "w", encoding="utf-8") as f:
            f.write("invalid json")

        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = items_path
            loader.option_groups_json_path = temp_data_dir / "option_groups.json"
            loader._items_cache = {}
            loader._option_groups_cache = {}

            with pytest.raises(RuntimeError, match="Invalid JSON in items data file"):
                loader._load_cache()

    def test_load_cache_not_list(self, temp_data_dir):
        """リスト以外のデータ形式の場合のエラー"""
        items_path = temp_data_dir / "items.json"
        option_groups_path = temp_data_dir / "option_groups.json"

        with open(items_path, "w", encoding="utf-8") as f:
            json.dump({"not": "a list"}, f)

        with open(option_groups_path, "w", encoding="utf-8") as f:
            json.dump([], f)

        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = items_path
            loader.option_groups_json_path = option_groups_path
            loader._items_cache = {}
            loader._option_groups_cache = {}

            with pytest.raises(RuntimeError, match="Items data must be a list"):
                loader._load_cache()

    def test_load_items_with_hierarchy(self, loader_with_temp_data):
        """階層構造を持つ商品の読み込み"""
        items = loader_with_temp_data.load_items_with_hierarchy("store-001")

        # 単品提供可能な商品のみが返される
        assert len(items) == 1
        assert items[0].id == "item-001"
        assert items[0].name == "ハンバーガー"

        # オプショングループが展開されている
        assert len(items[0].option_groups) == 1
        assert items[0].option_groups[0].id == "group-001"
        assert items[0].option_groups[0].title == "トッピング"

        # オプショングループ内の商品が展開されている
        assert len(items[0].option_groups[0].items) == 1
        assert items[0].option_groups[0].items[0].id == "item-002"
        assert items[0].option_groups[0].items[0].name == "チーズ"

    def test_load_items_with_hierarchy_different_store(self, loader_with_temp_data):
        """異なる店舗IDの場合"""
        items = loader_with_temp_data.load_items_with_hierarchy("store-002")

        # store-002の商品のみが返される
        assert len(items) == 1
        assert items[0].id == "item-003"
        assert items[0].name == "ピザ"

    def test_load_items_with_hierarchy_no_items(self, loader_with_temp_data):
        """該当する商品がない場合"""
        items = loader_with_temp_data.load_items_with_hierarchy("store-999")

        assert len(items) == 0

    def test_transform_item_data_success(self, loader_with_temp_data, sample_items_data):
        """商品データの変換が成功する"""
        menu_item = loader_with_temp_data._transform_item_data(sample_items_data[0])

        assert menu_item is not None
        assert menu_item.id == "item-001"
        assert menu_item.name == "ハンバーガー"
        assert menu_item.takeout_price == 500
        assert menu_item.takeout_tax_rate == 8
        assert menu_item.can_serve_alone is True

    def test_transform_item_data_missing_fields(self, loader_with_temp_data):
        """必須フィールドが欠けている場合"""
        invalid_data = {
            "_id": "item-invalid",
            # 必須フィールドが欠けている
        }

        menu_item = loader_with_temp_data._transform_item_data(invalid_data)

        # デフォルト値で作成される
        assert menu_item is not None
        assert menu_item.id == "item-invalid"
        assert menu_item.name == ""
        assert menu_item.takeout_price == 0

    def test_transform_option_group_data_success(self, loader_with_temp_data, sample_option_groups_data):
        """オプショングループデータの変換が成功する"""
        option_group = loader_with_temp_data._transform_option_group_data(sample_option_groups_data[0])

        assert option_group is not None
        assert option_group.id == "group-001"
        assert option_group.title == "トッピング"
        assert option_group.quantity["min"] == 0
        assert option_group.quantity["max"] == 3
        assert option_group.quantity["max_same_option"] == 2

    def test_circular_reference_prevention(self, temp_data_dir):
        """循環参照の防止"""
        # 循環参照するデータを作成
        items_data = [
            {
                "_id": "item-a",
                "delivery_store_id": "store-001",
                "can_serve_alone": True,
                "order_method": "TAKE_OUT",
                "title": {"translation": {"ja": "商品A"}},
                "takeout": {"price": 100, "tax_rate": 8},
                "delivery_store_option_group_sort_objects": [{"id": "group-x", "sort_index": 0}],
            }
        ]

        option_groups_data = [
            {
                "_id": "group-x",
                "title": {"translation": {"ja": "グループX"}},
                "quantity": {"min": 0, "max": 1},
                "delivery_store_item_sort_objects": [{"id": "item-a", "sort_index": 0}],  # 循環参照
            }
        ]

        items_path = temp_data_dir / "items.json"
        option_groups_path = temp_data_dir / "option_groups.json"

        with open(items_path, "w", encoding="utf-8") as f:
            json.dump(items_data, f)

        with open(option_groups_path, "w", encoding="utf-8") as f:
            json.dump(option_groups_data, f)

        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = items_path
            loader.option_groups_json_path = option_groups_path
            loader._items_cache = {}
            loader._option_groups_cache = {}
            loader._load_cache()

        # 循環参照があっても無限ループにならない
        items = loader.load_items_with_hierarchy("store-001")
        assert len(items) == 1
        assert items[0].id == "item-a"

    def test_max_depth_limit(self, loader_with_temp_data):
        """最大深度制限のテスト"""
        # MAX_DEPTHを超える深さの処理をテスト
        visited_items = set()
        visited_groups = set()

        # 深度がMAX_DEPTHを超えた場合
        groups = loader_with_temp_data._load_option_groups_for_item(
            "item-001", MenuItemLoader.MAX_DEPTH + 1, visited_items, visited_groups
        )

        assert len(groups) == 0  # 深度制限により空リストが返る

    def test_description_handling(self, loader_with_temp_data):
        """description フィールドの処理"""
        item_data = {
            "_id": "item-desc",
            "title": {"translation": {"ja": "商品"}},
            "description": {"translation": {"ja": "商品の説明"}},
            "takeout": {"price": 100, "tax_rate": 8},
        }

        menu_item = loader_with_temp_data._transform_item_data(item_data)
        assert menu_item.description == "商品の説明"

        # description が dict でない場合
        item_data["description"] = "文字列"
        menu_item = loader_with_temp_data._transform_item_data(item_data)
        assert menu_item.description == ""

    def test_sort_index_ordering(self, temp_data_dir):
        """sort_indexによる並び順のテスト"""
        items_data = [
            {
                "_id": "item-main",
                "delivery_store_id": "store-001",
                "can_serve_alone": True,
                "order_method": "TAKE_OUT",
                "title": {"translation": {"ja": "メイン"}},
                "takeout": {"price": 100, "tax_rate": 8},
                "delivery_store_option_group_sort_objects": [
                    {"id": "group-2", "sort_index": 2},
                    {"id": "group-1", "sort_index": 1},
                    {"id": "group-3", "sort_index": 3},
                ],
            }
        ]

        option_groups_data = [
            {"_id": "group-1", "title": {"translation": {"ja": "グループ1"}}, "quantity": {}},
            {"_id": "group-2", "title": {"translation": {"ja": "グループ2"}}, "quantity": {}},
            {"_id": "group-3", "title": {"translation": {"ja": "グループ3"}}, "quantity": {}},
        ]

        items_path = temp_data_dir / "items.json"
        option_groups_path = temp_data_dir / "option_groups.json"

        with open(items_path, "w", encoding="utf-8") as f:
            json.dump(items_data, f)

        with open(option_groups_path, "w", encoding="utf-8") as f:
            json.dump(option_groups_data, f)

        with patch.object(MenuItemLoader, "__init__", lambda self: None):
            loader = MenuItemLoader()
            loader.items_json_path = items_path
            loader.option_groups_json_path = option_groups_path
            loader._items_cache = {}
            loader._option_groups_cache = {}
            loader._load_cache()

        items = loader.load_items_with_hierarchy("store-001")

        # sort_indexの順番で並んでいることを確認
        assert len(items[0].option_groups) == 3
        assert items[0].option_groups[0].id == "group-1"
        assert items[0].option_groups[1].id == "group-2"
        assert items[0].option_groups[2].id == "group-3"
