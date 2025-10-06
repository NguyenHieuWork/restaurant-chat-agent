"""メニューキャッシュリポジトリの実装"""

import logging

from app.core.interfaces.repositories.menu_item_cache_repository_interface import IMenuItemCacheRepository
from app.core.models.menu import MenuItem, OptionGroup

logger = logging.getLogger(__name__)


class MenuItemCacheRepository(IMenuItemCacheRepository):
    """キャッシュからメニューデータを取得するリポジトリの実装

    セッション初期化時にロードされたメニューデータをメモリ上で管理し、
    高速なアクセスを提供する。
    """

    def __init__(self, menu_items: list[MenuItem]):
        """
        Args:
            menu_items: セッション初期化時にロードされたメニューアイテムのリスト
        """
        self.menu_items = menu_items
        self.item_by_name: dict[str, MenuItem] = {}
        self._build_item_index(self.menu_items)

    def _build_item_index(self, items: list[MenuItem], depth: int = 0) -> None:
        """商品インデックスを構築（再帰的）"""
        if depth > 5:  # 最大深度制限
            return

        for item in items:
            # 商品名をキーにして保存
            self.item_by_name[item.name] = item

            # オプショングループ内の商品も再帰的にインデックス化
            for group in item.option_groups:
                self._build_item_index(group.items, depth + 1)

    def find_by_name(self, name: str) -> MenuItem | None:
        """商品名で商品を検索"""
        return self.item_by_name.get(name)

    def find_by_keyword(self, keyword: str, only_standalone: bool = True) -> list[MenuItem]:
        """キーワードで商品を検索

        Args:
            keyword: 検索キーワード
            only_standalone: 単品提供可能な商品のみを対象にするか

        Returns:
            マッチした商品のリスト
        """
        matches = []
        for name, item in self.item_by_name.items():
            if keyword in name:
                if only_standalone and not item.can_serve_alone:
                    continue
                matches.append(item)
        return matches

    def get_all_items(self) -> list[MenuItem]:
        """すべての商品を取得"""
        return self.menu_items

    def find_option_in_item(self, menu_item: MenuItem, option_name: str) -> tuple[MenuItem, OptionGroup] | None:
        """商品内のオプションを検索

        Args:
            menu_item: 検索対象の商品
            option_name: オプション名

        Returns:
            (オプション商品, 所属グループ) のタプル、見つからない場合はNone
        """
        for group in menu_item.option_groups:
            for option_item in group.items:
                if option_item.name == option_name:
                    return (option_item, group)
        return None
