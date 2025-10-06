"""メニューリポジトリの実装"""

from app.core.interfaces.repositories.menu_repository import IMenuRepository
from app.core.models.store import Menu


class MenuCacheRepository(IMenuRepository):
    """メニューデータのキャッシュリポジトリ実装"""

    def __init__(self, store_id: str, menus: list[Menu] | None = None):
        """
        Args:
            store_id: 店舗ID
            menus: 初期メニューデータ
        """
        self._menu_cache: dict[str, list[Menu]] = {}

        # 初期データがあればキャッシュに格納
        if menus is not None:
            self._menu_cache[store_id] = menus

    def get_menus_by_store_id(self, delivery_store_id: str) -> list[Menu]:
        """店舗IDからメニュー一覧を取得"""
        return self._menu_cache.get(delivery_store_id, []).copy()
