"""商品とオプショングループの階層構造を展開するローダー"""

import json
import logging
from pathlib import Path
from typing import Any

from app.core.models.menu import MenuItem, OptionGroup

logger = logging.getLogger(__name__)


class MenuItemLoader:
    """商品とオプショングループの階層構造を展開するローダー

    循環参照を考慮して最大5層まで展開する
    """

    MAX_DEPTH = 5  # 最大展開階層数

    def __init__(self):
        # デモデータのパスを設定
        demo_data_path = Path(__file__).parent.parent.parent.parent / "demo_data"
        self.items_json_path = demo_data_path / "items.json"
        self.option_groups_json_path = demo_data_path / "option_groups.json"

        self._items_cache: dict[str, dict[str, Any]] = {}
        self._option_groups_cache: dict[str, dict[str, Any]] = {}
        self._load_cache()

    def _load_cache(self) -> None:
        """JSONデータをキャッシュに読み込む"""
        # アイテムデータの読み込み
        logger.info(f"Loading items from: {self.items_json_path}")
        try:
            with open(self.items_json_path, encoding="utf-8") as f:
                items_data = json.load(f)
        except FileNotFoundError:
            raise RuntimeError(f"Items data file not found: {self.items_json_path}")
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON in items data file: {e}")

        if not isinstance(items_data, list):
            raise RuntimeError(f"Items data must be a list, got {type(items_data).__name__}")

        for item in items_data:
            if isinstance(item, dict) and "_id" in item:
                self._items_cache[item["_id"]] = item

        # オプショングループデータの読み込み
        try:
            with open(self.option_groups_json_path, encoding="utf-8") as f:
                groups_data = json.load(f)
        except FileNotFoundError:
            raise RuntimeError(f"Option groups data file not found: {self.option_groups_json_path}")
        except json.JSONDecodeError as e:
            raise RuntimeError(f"Invalid JSON in option groups data file: {e}")

        if not isinstance(groups_data, list):
            raise RuntimeError(f"Option groups data must be a list, got {type(groups_data).__name__}")

        for group in groups_data:
            if isinstance(group, dict) and "_id" in group:
                self._option_groups_cache[group["_id"]] = group

    def load_items_with_hierarchy(self, delivery_store_id: str) -> list[MenuItem]:
        """指定された店舗の商品を階層構造付きで読み込む

        Args:
            delivery_store_id: 店舗ID

        Returns:
            階層構造を持つMenuItemのリスト（単品提供可能商品のみ）
        """
        logger.info(f"Loading items for store: {delivery_store_id}")
        logger.info(f"Total items in cache: {len(self._items_cache)}")
        result_items = []

        # 指定された店舗の商品を取得
        for item_id, item_data in self._items_cache.items():
            if item_data.get("delivery_store_id") != delivery_store_id:
                continue

            # 単品提供可能かつテイクアウト可能な商品、または品切れ商品
            if not item_data.get("can_serve_alone", True):
                continue

            if item_data.get("order_method", "TAKE_OUT") not in ["TAKE_OUT", "BOTH"]:
                continue

            # 商品データを変換
            menu_item = self._transform_item_data(item_data)
            if menu_item:
                # オプショングループを階層的に展開
                visited_items = {item_id}  # 循環参照防止用
                visited_groups = set()
                menu_item.option_groups = self._load_option_groups_for_item(item_id, 1, visited_items, visited_groups)

                result_items.append(menu_item)

        return result_items

    def _transform_item_data(self, raw_data: dict[str, Any]) -> MenuItem | None:
        """JSONデータからMenuItemを生成"""
        try:
            takeout_data = raw_data.get("takeout", {})
            title_obj = raw_data.get("title", {})
            title_data = title_obj.get("translation", {}) if isinstance(title_obj, dict) else {}

            # takeout, title, descriptionが文字列や辞書でない場合のデフォルト処理
            if not isinstance(takeout_data, dict):
                takeout_data = {}
            if not isinstance(title_data, dict):
                title_data = {}

            # descriptionの処理
            description_text = ""
            desc_data = raw_data.get("description")
            if isinstance(desc_data, dict):
                trans_data = desc_data.get("translation")
                if isinstance(trans_data, dict):
                    description_text = trans_data.get("ja", "")

            result = {
                "id": raw_data.get("_id", ""),
                "delivery_store_id": raw_data.get("delivery_store_id", ""),
                "delivery_store_option_group_sort_objects": raw_data.get(
                    "delivery_store_option_group_sort_objects", []
                ),
                "sales_end_at": raw_data.get("sales_end_at"),
                "sales_start_at": raw_data.get("sales_start_at"),
                "sales_state": raw_data.get("sales_state", "AVAILABLE"),
                "takeout_price": takeout_data.get("price", 0),
                "takeout_tax_rate": takeout_data.get("tax_rate", 0),
                "takeout_pos_code": takeout_data.get("pos_code"),
                "takeout_pos_code_case_option_group_item": takeout_data.get("pos_code_case_option_group_item"),
                "takeout_available": True,  # JSONにはないのでデフォルト値を使用
                "name": title_data.get("ja", ""),
                "kana_name": title_data.get("ja_kana", ""),
                "description": description_text,
                "can_serve_alone": raw_data.get("can_serve_alone", True),
                "available": True,  # JSONにはないのでデフォルト値を使用
                "order_method": raw_data.get("order_method", "TAKE_OUT"),
                "sales_period_type": raw_data.get("sales_period_type", "NONE"),
                "relative_sales_start_at": raw_data.get("relative_sales_start_at"),
                "relative_sales_end_at": raw_data.get("relative_sales_end_at"),
                "limit_of_purchase": raw_data.get("limit_of_purchase"),
                "unit_price": takeout_data.get("price", 0),
            }

            return MenuItem.model_validate(result)
        except Exception as e:
            logger.error(f"商品データの変換に失敗: {e}, データ: {raw_data.get('_id', 'unknown')}")
            logger.exception("詳細なエラー情報:")
            return None

    def _transform_option_group_data(self, raw_data: dict[str, Any]) -> OptionGroup | None:
        """JSONデータからOptionGroupを生成"""
        try:
            quantity_data = raw_data.get("quantity", {})
            title_data = raw_data.get("title", {}).get("translation", {})

            result = {
                "id": raw_data.get("_id", ""),
                "title": title_data.get("ja", ""),
                "delivery_store_item_sort_objects": raw_data.get("delivery_store_item_sort_objects", []),
                "quantity": {
                    "min": quantity_data.get("min", 0),
                    "max": quantity_data.get("max", 1),
                    "max_same_option": quantity_data.get("max_same_option", 1),
                },
            }

            return OptionGroup.model_validate(result)
        except Exception as e:
            logger.error(f"オプショングループデータの変換に失敗: {e}")
            return None

    def _load_option_groups_for_item(
        self, item_id: str, depth: int, visited_items: set[str], visited_groups: set[str]
    ) -> list[OptionGroup]:
        """商品に紐づくオプショングループを階層的に読み込む"""
        if depth > self.MAX_DEPTH:
            return []

        option_groups = []
        item_data = self._items_cache.get(item_id)
        if not item_data:
            return []

        # 商品のdelivery_store_option_group_sort_objectsから取得
        group_refs = item_data.get("delivery_store_option_group_sort_objects", [])

        for group_ref in sorted(group_refs, key=lambda x: x.get("sort_index", 0)):
            if not isinstance(group_ref, dict):
                continue

            group_id = group_ref.get("id")
            if not group_id or group_id in visited_groups:
                continue

            group_data = self._option_groups_cache.get(group_id)
            if not group_data:
                continue

            # オプショングループを作成
            visited_groups.add(group_id)
            option_group = self._transform_option_group_data(group_data)

            if option_group:
                # このグループに属する商品を階層的に読み込む
                if depth < self.MAX_DEPTH:
                    option_group.items = self._load_items_for_group(
                        group_id, depth + 1, visited_items.copy(), visited_groups.copy()
                    )

                option_groups.append(option_group)

        return option_groups

    def _load_items_for_group(
        self, group_id: str, depth: int, visited_items: set[str], visited_groups: set[str]
    ) -> list[MenuItem]:
        """オプショングループに紐づく商品を階層的に読み込む"""
        if depth > self.MAX_DEPTH:
            return []

        items = []
        group_data = self._option_groups_cache.get(group_id)
        if not group_data:
            return []

        # グループのdelivery_store_item_sort_objectsから取得
        item_refs = group_data.get("delivery_store_item_sort_objects", [])

        for item_ref in sorted(item_refs, key=lambda x: x.get("sort_index", 0)):
            if not isinstance(item_ref, dict):
                continue

            item_id = item_ref.get("id")
            if not item_id or item_id in visited_items:
                continue

            item_data = self._items_cache.get(item_id)
            if not item_data:
                continue

            # 商品を作成
            visited_items.add(item_id)
            menu_item = self._transform_item_data(item_data)

            if menu_item:
                # この商品のオプショングループを階層的に読み込む
                if depth < self.MAX_DEPTH:
                    menu_item.option_groups = self._load_option_groups_for_item(
                        item_id, depth + 1, visited_items.copy(), visited_groups.copy()
                    )

                items.append(menu_item)

        return items
